from __future__ import annotations

from dataclasses import replace
import json
from pathlib import Path

import chromadb
from langchain_core.embeddings import Embeddings
import pytest

from app.agent_core.citation_builder import build_legal_citation
from app.agent_core.citation_validator import (
    LegalCitationValidationError,
    validate_legal_citation,
)
from app.agent_core.schemas import (
    LegalCitation,
    LegalEvidence,
    LegalEvidenceEntry,
)
from legal_knowledge.index_builder import LegalIndexBuilder, LegalVectorRecord
from legal_knowledge.models import LegalDatasetBundle
from legal_knowledge.parser import parse_registered_datasets
from legal_knowledge.provenance import (
    LegalProvenanceError,
    validate_bundle_provenance,
    validate_citation_provenance,
    validate_evidence_provenance,
    validate_provenance,
    validate_retriever_provenance,
    validate_snapshot_integrity,
    validate_vector_store_provenance,
)
from legal_knowledge.registry import DATASETS_ROOT
from legal_knowledge.retriever import LegalArticleResult
from legal_knowledge.vector_store import (
    LEGAL_STAGING_COLLECTION_NAME,
    LegalVectorStore,
)


class StableEmbeddings(Embeddings):
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [
            [float(len(text)), float(text.count("合同")), 1.0]
            for text in texts
        ]

    def embed_query(self, text: str) -> list[float]:
        return [float(len(text)), float(text.count("合同")), 1.0]


@pytest.fixture
def provenance_fixture(tmp_path: Path):
    bundle = parse_registered_datasets()
    client = chromadb.PersistentClient(path=str(tmp_path / "chroma"))
    staging = LegalVectorStore(
        embeddings=StableEmbeddings(),
        client=client,
        collection_name=LEGAL_STAGING_COLLECTION_NAME,
    )
    builder = LegalIndexBuilder(
        staging,
        manifest_path=tmp_path / "manifest.json",
    )
    records = builder.build_records(bundle)
    document = bundle.documents[0]
    article = next(
        item
        for item in bundle.articles
        if item.document_id == document.id
    )
    record = next(item for item in records if item.id == article.id)
    return bundle, document, article, record, staging


def _evidence(article, document, record: LegalVectorRecord) -> LegalEvidenceEntry:
    metadata = record.metadata
    return LegalEvidenceEntry(
        evidence_id="L1",
        evidence=LegalEvidence(
            article_id=article.id,
            document_id=document.id,
            document_version=metadata["version"],
            law_name=article.law_name,
            article_number=article.article_number,
            content=article.content,
            category=article.category,
            status=article.status,
            effective_date=article.effective_date,
            source=article.source,
            source_url=article.source_url,
            content_hash=article.content_hash,
            score=1.0,
        ),
    )


def test_article_vector_retriever_evidence_and_citation_chain_passes(
    provenance_fixture,
) -> None:
    _, document, article, record, _ = provenance_fixture
    result = LegalArticleResult(
        article_id=article.id,
        law_name=article.law_name,
        article_number=article.article_number,
        content=article.content,
        score=1.0,
        metadata=dict(record.metadata),
    )
    entry = _evidence(article, document, record)
    citation = build_legal_citation(entry)

    validate_provenance(article, record.metadata, document=document)
    validate_retriever_provenance(
        article,
        record.metadata,
        result,
        document=document,
    )
    validate_evidence_provenance(
        article,
        entry.evidence,
        document=document,
    )
    validate_citation_provenance(
        article,
        record.metadata,
        citation,
        document=document,
    )

    assert citation.version == article.version
    assert citation.source_url == article.source_url
    assert citation.content_hash == article.content_hash


def test_complete_vector_store_provenance_passes(
    provenance_fixture,
    tmp_path: Path,
) -> None:
    bundle, _, _, _, staging = provenance_fixture
    builder = LegalIndexBuilder(
        staging,
        manifest_path=tmp_path / "vector-audit-manifest.json",
    )
    builder.build(bundle)

    validate_vector_store_provenance(bundle, staging)


def test_source_snapshot_hash_is_unchanged(provenance_fixture) -> None:
    bundle, document, _, _, _ = provenance_fixture

    validate_snapshot_integrity(document)
    validate_bundle_provenance(bundle)


def test_modified_snapshot_is_detected_and_blocks_build(
    provenance_fixture,
    tmp_path: Path,
) -> None:
    bundle, document, _, _, staging = provenance_fixture
    snapshot = tmp_path / document.source_snapshot
    snapshot.parent.mkdir(parents=True)
    snapshot.write_bytes(
        (DATASETS_ROOT / document.source_snapshot).read_bytes() + b"modified"
    )

    with pytest.raises(LegalProvenanceError) as captured:
        validate_snapshot_integrity(document, datasets_root=tmp_path)

    assert {issue.code for issue in captured.value.issues} == {"HASH_MISMATCH"}
    assert all("modified" not in issue.message for issue in captured.value.issues)

    blocked_builder = LegalIndexBuilder(
        staging,
        manifest_path=tmp_path / "blocked-manifest.json",
        datasets_root=tmp_path,
    )
    with pytest.raises(LegalProvenanceError, match="HASH_MISMATCH"):
        blocked_builder.build(bundle)
    assert staging.count == 0
    assert not (tmp_path / "blocked-manifest.json").exists()


def test_version_isolation_preserves_old_citation(
    provenance_fixture,
) -> None:
    _, document, article_v1, record_v1, _ = provenance_fixture
    entry_v1 = _evidence(article_v1, document, record_v1)
    citation_v1 = build_legal_citation(entry_v1)
    article_v11 = replace(article_v1, version="1.1")
    metadata_v11 = {**record_v1.metadata, "version": "1.1"}

    validate_citation_provenance(
        article_v1,
        record_v1.metadata,
        citation_v1,
        document=document,
    )
    assert citation_v1.version == "1.0"

    with pytest.raises(LegalProvenanceError) as captured:
        validate_citation_provenance(
            article_v11,
            metadata_v11,
            citation_v1,
            document=document,
        )

    assert "PROVENANCE_MISMATCH" in {
        issue.code for issue in captured.value.issues
    }
    assert citation_v1.version == "1.0"


def test_citation_rebuild_is_reproducible(provenance_fixture) -> None:
    _, document, article, record, _ = provenance_fixture
    entry = _evidence(article, document, record)

    citation_a = build_legal_citation(entry)
    citation_b = build_legal_citation(entry)

    fields = (
        "law_name",
        "article_number",
        "version",
        "source_url",
        "content_hash",
    )
    assert {
        field: getattr(citation_a, field)
        for field in fields
    } == {
        field: getattr(citation_b, field)
        for field in fields
    }


def test_invalid_unbacked_citation_is_blocked(provenance_fixture) -> None:
    _, document, article, record, _ = provenance_fixture
    forged = LegalCitation(
        citation_id="LC9",
        evidence_id="L9",
        article_id="nonexistent-article",
        law_name=article.law_name,
        article_number=article.article_number,
        status=article.status,
        effective_date=article.effective_date,
        source=article.source,
        version=article.version,
        source_url=article.source_url,
        content_hash=article.content_hash,
    )

    with pytest.raises(LegalProvenanceError) as captured:
        validate_citation_provenance(
            article,
            record.metadata,
            forged,
            document=document,
        )
    assert "PROVENANCE_MISMATCH" in {
        issue.code for issue in captured.value.issues
    }

    with pytest.raises(
        LegalCitationValidationError,
        match="evidence_id does not exist",
    ):
        validate_legal_citation(forged, [])


def test_provenance_errors_contain_no_sensitive_or_source_content(
    provenance_fixture,
) -> None:
    _, document, article, record, _ = provenance_fixture
    invalid = {**record.metadata, "content_hash": "0" * 64}

    with pytest.raises(LegalProvenanceError) as captured:
        validate_provenance(article, invalid, document=document)

    serialized = json.dumps(
        [issue.to_dict() for issue in captured.value.issues],
        ensure_ascii=False,
    )
    forbidden = (
        article.content,
        "user_id",
        "jwt",
        "password",
        "prompt",
        "llm_output",
    )
    assert all(value not in serialized for value in forbidden)
