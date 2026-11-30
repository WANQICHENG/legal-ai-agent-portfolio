from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import chromadb
from langchain_core.embeddings import Embeddings
import pytest

from legal_knowledge import index_builder
from legal_knowledge.index_builder import (
    LEGAL_VECTOR_METADATA_FIELDS,
    LegalIndexBuilder,
)
from legal_knowledge.ingestion import main
from legal_knowledge.parser import parse_registered_datasets
from legal_knowledge.vector_store import (
    LEGAL_COLLECTION_NAME,
    LEGAL_STAGING_COLLECTION_NAME,
    LegalVectorStore,
)


class DeterministicEmbeddings(Embeddings):
    model_name = "all-MiniLM-L6-v2"

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vector(text)

    @staticmethod
    def _vector(text: str) -> list[float]:
        return [
            float(len(text)),
            float(text.count("合同")),
            float(text.count("数据")),
            1.0,
        ]


@pytest.fixture
def bundle():
    return parse_registered_datasets()


@pytest.fixture
def isolated_index(tmp_path: Path):
    client = chromadb.PersistentClient(path=str(tmp_path / "chroma"))
    staging = LegalVectorStore(
        tmp_path,
        embeddings=DeterministicEmbeddings(),
        client=client,
        collection_name=LEGAL_STAGING_COLLECTION_NAME,
    )
    builder = LegalIndexBuilder(
        staging,
        embedding_model="all-MiniLM-L6-v2",
        manifest_path=tmp_path / "manifest.json",
    )
    return client, staging, builder, tmp_path / "manifest.json"


def _collection_names(client: Any) -> set[str]:
    return {
        collection.name if hasattr(collection, "name") else str(collection)
        for collection in client.list_collections()
    }


def _stable_export(store: LegalVectorStore) -> dict[str, object]:
    raw = store.export()
    ids = list(raw.get("ids") or [])
    documents = list(raw.get("documents") or [])
    metadatas = list(raw.get("metadatas") or [])
    raw_embeddings = raw.get("embeddings")
    embeddings = [] if raw_embeddings is None else list(raw_embeddings)
    return {
        record_id: {
            "document": document,
            "metadata": metadata,
            "embedding": [float(value) for value in embedding],
        }
        for record_id, document, metadata, embedding in zip(
            ids,
            documents,
            metadatas,
            embeddings,
            strict=True,
        )
    }


def test_build_writes_only_staging_and_generates_manifest(
    bundle,
    isolated_index,
) -> None:
    client, staging, builder, manifest_path = isolated_index

    manifest = builder.build(bundle)

    assert staging.count == 16
    assert _collection_names(client) == {LEGAL_STAGING_COLLECTION_NAME}
    assert manifest.status == "STAGED"
    assert manifest.source_count == 16
    assert manifest.vector_count == 16
    assert manifest.embedding_model == "all-MiniLM-L6-v2"
    assert manifest.dimension == 4

    stored_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert stored_manifest["collection"] == LEGAL_COLLECTION_NAME
    assert stored_manifest["staging_collection"] == LEGAL_STAGING_COLLECTION_NAME
    assert stored_manifest["status"] == "STAGED"


def test_every_vector_has_traceable_legal_metadata(
    bundle,
    isolated_index,
) -> None:
    _, staging, builder, _ = isolated_index
    builder.build(bundle)

    raw = staging.get()
    assert len(raw["ids"]) == 16
    documents = {document.id: document for document in bundle.documents}
    articles = {article.id: article for article in bundle.articles}

    for record_id, metadata in zip(
        raw["ids"],
        raw["metadatas"],
        strict=True,
    ):
        article = articles[record_id]
        document = documents[article.document_id]
        assert set(metadata) == set(LEGAL_VECTOR_METADATA_FIELDS)
        assert metadata["article_id"] == article.id
        assert metadata["document_id"] == document.id
        assert metadata["document_number"] == document.document_number
        assert metadata["version"] == article.version
        assert metadata["source_url"] == article.source_url
        assert metadata["content_hash"] == article.content_hash
        assert metadata["document_hash"] == document.content_hash
        forbidden = {
            "user_id",
            "jwt",
            "token",
            "password",
            "contract_text",
            "prompt",
            "model_output",
        }
        assert set(metadata).isdisjoint(forbidden)


def test_publish_copies_validated_staging_to_legal_laws(
    bundle,
    isolated_index,
) -> None:
    client, staging, builder, manifest_path = isolated_index
    builder.build(bundle)
    production = staging.sibling(LEGAL_COLLECTION_NAME)

    manifest = builder.publish(bundle, production)

    assert staging.count == 16
    assert production.count == 16
    assert _collection_names(client) == {
        LEGAL_STAGING_COLLECTION_NAME,
        LEGAL_COLLECTION_NAME,
    }
    production_records = _stable_export(production)
    staging_records = _stable_export(staging)
    assert production_records.keys() == staging_records.keys()
    for record_id in production_records:
        assert production_records[record_id]["document"] == (
            staging_records[record_id]["document"]
        )
        assert production_records[record_id]["metadata"] == (
            staging_records[record_id]["metadata"]
        )
        assert production_records[record_id]["embedding"] == pytest.approx(
            staging_records[record_id]["embedding"],
            rel=1e-6,
        )
    assert manifest.status == "SUCCESS"
    assert json.loads(manifest_path.read_text(encoding="utf-8"))["status"] == (
        "SUCCESS"
    )


def test_rebuild_is_idempotent(bundle, isolated_index) -> None:
    _, staging, builder, _ = isolated_index

    first_manifest = builder.build(bundle)
    first_records = _stable_export(staging)
    second_manifest = builder.build(bundle)
    second_records = _stable_export(staging)

    assert first_records == second_records
    assert first_manifest.vector_count == second_manifest.vector_count == 16
    assert staging.count == 16


def test_invalid_staging_does_not_overwrite_production(
    bundle,
    isolated_index,
) -> None:
    _, staging, builder, _ = isolated_index
    builder.build(bundle)
    production = staging.sibling(LEGAL_COLLECTION_NAME)
    production.upsert(
        ids=["existing"],
        documents=["existing legal record"],
        embeddings=[[1.0, 0.0, 0.0, 0.0]],
        metadatas=[{"status": "active"}],
    )
    staging.clear()

    with pytest.raises(ValueError, match="vector count"):
        builder.publish(bundle, production)

    assert production.count == 1
    assert production.get()["ids"] == ["existing"]



def test_publish_failure_restores_previous_production(
    bundle,
    isolated_index,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, staging, builder, manifest_path = isolated_index
    builder.build(bundle)
    production = staging.sibling(LEGAL_COLLECTION_NAME)
    production.upsert(
        ids=["existing"],
        documents=["existing legal record"],
        embeddings=[[1.0, 0.0, 0.0, 0.0]],
        metadatas=[{"status": "active"}],
    )
    previous = _stable_export(production)
    original_validate = index_builder._validate_store

    def fail_production_validation(store, checked_bundle) -> None:
        if store.collection_name == LEGAL_COLLECTION_NAME:
            raise index_builder.LegalIndexValidationError(
                "simulated production validation failure"
            )
        original_validate(store, checked_bundle)

    monkeypatch.setattr(
        index_builder,
        "_validate_store",
        fail_production_validation,
    )

    with pytest.raises(
        index_builder.LegalIndexValidationError,
        match="simulated production",
    ):
        builder.publish(bundle, production)

    assert _stable_export(production) == previous
    assert json.loads(manifest_path.read_text(encoding="utf-8"))["status"] == (
        "STAGED"
    )

def test_explicit_cli_modes_delegate_without_default_write(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    calls: list[str] = []

    class FakeBuilder:
        def build(self, bundle):
            calls.append("build")
            return _manifest("STAGED", len(bundle.articles))

        def publish_to_default(self, bundle):
            calls.append("publish")
            return _manifest("SUCCESS", len(bundle.articles))

    monkeypatch.setattr(
        index_builder,
        "create_default_index_builder",
        lambda **_: FakeBuilder(),
    )

    assert main(["--build-index", "--manifest", str(tmp_path / "build.json")]) == 0
    build_output = capsys.readouterr().out
    assert "Status: STAGED" in build_output
    assert "Published: NO" in build_output

    assert main(
        ["--publish-index", "--manifest", str(tmp_path / "publish.json")]
    ) == 0
    publish_output = capsys.readouterr().out
    assert "Status: SUCCESS" in publish_output
    assert "Published: YES" in publish_output
    assert calls == ["build", "publish"]


def _manifest(status: str, count: int) -> SimpleNamespace:
    return SimpleNamespace(
        document_count=3,
        source_count=count,
        vector_count=count,
        collection=LEGAL_COLLECTION_NAME,
        status=status,
    )
