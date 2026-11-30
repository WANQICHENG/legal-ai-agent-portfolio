"""Validated staged build and rollback-safe publish for Legal Knowledge."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Sequence

from .models import LegalArticle, LegalDatasetBundle, LegalDocument
from .provenance import validate_bundle_provenance
from .registry import DATASETS_ROOT
from .validator import validate_article, validate_document
from .vector_store import (
    LEGAL_COLLECTION_NAME,
    LEGAL_STAGING_COLLECTION_NAME,
    LegalVectorStore,
)


DEFAULT_EMBEDDING_MODEL = "all-MiniLM-L6-v2"
DEFAULT_MANIFEST_PATH = Path(__file__).resolve().parent / "manifests" / "latest.json"

LEGAL_VECTOR_METADATA_FIELDS = (
    "document_id",
    "article_id",
    "law_name",
    "article_number",
    "document_number",
    "version",
    "effective_date",
    "status",
    "source_url",
    "content_hash",
    "document_hash",
    "category",
    "source",
)


@dataclass(frozen=True, slots=True)
class LegalVectorRecord:
    id: str
    document: str
    embedding: tuple[float, ...]
    metadata: dict[str, str]


@dataclass(frozen=True, slots=True)
class LegalIndexManifest:
    dataset_version: str
    build_time: str
    collection: str
    staging_collection: str
    document_count: int
    source_count: int
    vector_count: int
    embedding_model: str
    dimension: int
    status: str

    def to_dict(self) -> dict[str, str | int]:
        return asdict(self)


class LegalIndexValidationError(ValueError):
    """Raised before publish when staged vectors do not match the bundle."""


class LegalIndexBuilder:
    def __init__(
        self,
        staging_store: LegalVectorStore,
        *,
        embedding_model: str = DEFAULT_EMBEDDING_MODEL,
        manifest_path: Path = DEFAULT_MANIFEST_PATH,
        datasets_root: Path = DATASETS_ROOT,
    ) -> None:
        if staging_store.collection_name != LEGAL_STAGING_COLLECTION_NAME:
            raise ValueError("index builder requires the legal staging collection")
        normalized_model = embedding_model.strip()
        if not normalized_model:
            raise ValueError("embedding model name must not be blank")
        self._staging_store = staging_store
        self._embedding_model = normalized_model
        self._manifest_path = manifest_path
        self._datasets_root = datasets_root

    def build_records(
        self,
        bundle: LegalDatasetBundle,
    ) -> tuple[LegalVectorRecord, ...]:
        validate_bundle_provenance(
            bundle,
            datasets_root=self._datasets_root,
        )
        documents = {
            document.id: validate_document(document)
            for document in bundle.documents
        }
        articles = tuple(validate_article(article) for article in bundle.articles)
        if not articles:
            raise LegalIndexValidationError("no legal articles to build")

        embedding_texts = [_embedding_text(article) for article in articles]
        embeddings = self._staging_store.embed_documents(embedding_texts)
        if len(embeddings) != len(articles):
            raise LegalIndexValidationError(
                "embedding provider returned an unexpected vector count"
            )
        dimensions = {len(vector) for vector in embeddings}
        if len(dimensions) != 1 or not dimensions or next(iter(dimensions)) <= 0:
            raise LegalIndexValidationError(
                "embedding provider returned inconsistent dimensions"
            )

        records = []
        for article, embedding in zip(articles, embeddings, strict=True):
            document = documents.get(article.document_id)
            if document is None:
                raise LegalIndexValidationError(
                    f"article {article.id} references an unknown document"
                )
            records.append(
                LegalVectorRecord(
                    id=article.id,
                    document=article.content,
                    embedding=tuple(float(value) for value in embedding),
                    metadata=_metadata(article, document),
                )
            )
        return tuple(records)

    def build(self, bundle: LegalDatasetBundle) -> LegalIndexManifest:
        records = self.build_records(bundle)
        self._staging_store.replace(
            ids=[record.id for record in records],
            documents=[record.document for record in records],
            embeddings=[record.embedding for record in records],
            metadatas=[record.metadata for record in records],
        )
        self.validate_staging(bundle)
        manifest = self._manifest(bundle, records, status="STAGED")
        self._write_manifest(manifest)
        return manifest

    def validate_staging(self, bundle: LegalDatasetBundle) -> None:
        _validate_store(self._staging_store, bundle)

    def publish(
        self,
        bundle: LegalDatasetBundle,
        production_store: LegalVectorStore,
    ) -> LegalIndexManifest:
        if production_store.collection_name != LEGAL_COLLECTION_NAME:
            raise ValueError("publish requires the legal production collection")

        validate_bundle_provenance(
            bundle,
            datasets_root=self._datasets_root,
        )
        self.validate_staging(bundle)
        staged = self._staging_store.export()
        backup = production_store.export()
        try:
            _replace_from_export(production_store, staged)
            _validate_store(production_store, bundle)
        except Exception:
            _replace_from_export(production_store, backup)
            raise

        records = _records_from_export(staged)
        manifest = self._manifest(bundle, records, status="SUCCESS")
        self._write_manifest(manifest)
        return manifest

    def publish_to_default(
        self,
        bundle: LegalDatasetBundle,
    ) -> LegalIndexManifest:
        validate_bundle_provenance(
            bundle,
            datasets_root=self._datasets_root,
        )
        self.validate_staging(bundle)
        production_store = self._staging_store.sibling(LEGAL_COLLECTION_NAME)
        return self.publish(bundle, production_store)

    def _manifest(
        self,
        bundle: LegalDatasetBundle,
        records: Sequence[LegalVectorRecord],
        *,
        status: str,
    ) -> LegalIndexManifest:
        versions = sorted({document.version for document in bundle.documents})
        dimension = len(records[0].embedding) if records else 0
        return LegalIndexManifest(
            dataset_version=",".join(versions),
            build_time=datetime.now(timezone.utc).isoformat(),
            collection=LEGAL_COLLECTION_NAME,
            staging_collection=LEGAL_STAGING_COLLECTION_NAME,
            document_count=len(bundle.documents),
            source_count=len(bundle.articles),
            vector_count=len(records),
            embedding_model=self._embedding_model,
            dimension=dimension,
            status=status,
        )

    def _write_manifest(self, manifest: LegalIndexManifest) -> None:
        self._manifest_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self._manifest_path.with_suffix(
            self._manifest_path.suffix + ".tmp"
        )
        temporary.write_text(
            json.dumps(
                manifest.to_dict(),
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
        temporary.replace(self._manifest_path)


def _embedding_text(article: LegalArticle) -> str:
    return "\n".join(
        (
            article.law_name,
            article.article_number,
            article.title,
            article.content,
        )
    )


def _metadata(
    article: LegalArticle,
    document: LegalDocument,
) -> dict[str, str]:
    return {
        "document_id": document.id,
        "article_id": article.id,
        "law_name": article.law_name,
        "article_number": article.article_number,
        "document_number": document.document_number,
        "version": article.version,
        "effective_date": article.effective_date,
        "status": article.status,
        "source_url": article.source_url,
        "content_hash": article.content_hash,
        "document_hash": document.content_hash,
        "category": article.category,
        "source": article.source,
    }


def _validate_store(
    store: LegalVectorStore,
    bundle: LegalDatasetBundle,
) -> None:
    expected_articles = {article.id: article for article in bundle.articles}
    expected_documents = {document.id: document for document in bundle.documents}
    raw = store.get()
    ids = [str(value) for value in (raw.get("ids") or [])]
    metadatas = list(raw.get("metadatas") or [])
    documents = list(raw.get("documents") or [])

    if store.count != len(expected_articles) or len(ids) != len(expected_articles):
        raise LegalIndexValidationError("vector count does not match article count")
    if len(set(ids)) != len(ids):
        raise LegalIndexValidationError("staged index contains duplicate article ids")
    if set(ids) != set(expected_articles):
        raise LegalIndexValidationError("staged article ids do not match dataset")
    if len(metadatas) != len(ids) or len(documents) != len(ids):
        raise LegalIndexValidationError("staged record fields are incomplete")

    for record_id, stored_document, raw_metadata in zip(
        ids,
        documents,
        metadatas,
        strict=True,
    ):
        article = expected_articles[record_id]
        document = expected_documents[article.document_id]
        metadata = {
            str(key): str(value)
            for key, value in (raw_metadata or {}).items()
            if value is not None
        }
        expected_metadata = _metadata(article, document)
        if set(metadata) != set(LEGAL_VECTOR_METADATA_FIELDS):
            raise LegalIndexValidationError(
                f"staged metadata fields are invalid for {record_id}"
            )
        if metadata != expected_metadata:
            raise LegalIndexValidationError(
                f"staged metadata values are invalid for {record_id}"
            )
        if str(stored_document) != article.content:
            raise LegalIndexValidationError(
                f"staged document content is invalid for {record_id}"
            )


def _records_from_export(raw: dict[str, Any]) -> tuple[LegalVectorRecord, ...]:
    ids = [str(value) for value in (raw.get("ids") or [])]
    documents = [str(value) for value in (raw.get("documents") or [])]
    metadatas = list(raw.get("metadatas") or [])
    raw_embeddings = raw.get("embeddings")
    embeddings = [] if raw_embeddings is None else list(raw_embeddings)
    if not (
        len(ids) == len(documents) == len(metadatas) == len(embeddings)
    ):
        raise LegalIndexValidationError("exported vector records are incomplete")
    return tuple(
        LegalVectorRecord(
            id=record_id,
            document=document,
            embedding=tuple(float(value) for value in embedding),
            metadata={
                str(key): str(value)
                for key, value in (metadata or {}).items()
                if value is not None
            },
        )
        for record_id, document, embedding, metadata in zip(
            ids,
            documents,
            embeddings,
            metadatas,
            strict=True,
        )
    )


def _replace_from_export(
    store: LegalVectorStore,
    raw: dict[str, Any],
) -> None:
    records = _records_from_export(raw)
    store.replace(
        ids=[record.id for record in records],
        documents=[record.document for record in records],
        embeddings=[record.embedding for record in records],
        metadatas=[record.metadata for record in records],
    )


def create_default_index_builder(
    *,
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
) -> LegalIndexBuilder:
    """Reuse the configured project embedding adapter for explicit CLI builds."""

    from app.core.config import get_settings
    from app.rag.embeddings import get_embedding_model

    settings = get_settings()
    staging_store = LegalVectorStore(
        embeddings=get_embedding_model(),
        collection_name=LEGAL_STAGING_COLLECTION_NAME,
    )
    return LegalIndexBuilder(
        staging_store,
        embedding_model=settings.embedding_model,
        manifest_path=manifest_path,
    )
