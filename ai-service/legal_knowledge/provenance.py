"""Deterministic end-to-end provenance verification for legal knowledge."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
from pathlib import Path
from typing import Any, Mapping, Protocol

from .models import LegalArticle, LegalDatasetBundle, LegalDocument
from .registry import DATASETS_ROOT


@dataclass(frozen=True, slots=True)
class ProvenanceIssue:
    code: str
    level: str
    object_type: str
    object_id: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


class LegalProvenanceError(ValueError):
    """Fail-closed error containing only content-independent issue metadata."""

    def __init__(self, issues: tuple[ProvenanceIssue, ...]) -> None:
        if not issues:
            raise ValueError("provenance error requires at least one issue")
        self.issues = issues
        super().__init__(f"{issues[0].code}: {issues[0].message}")


def validate_bundle_provenance(
    bundle: LegalDatasetBundle,
    *,
    datasets_root: Path = DATASETS_ROOT,
) -> None:
    """Verify source snapshots and Article content before build or publish."""

    documents = {document.id: document for document in bundle.documents}
    issues: list[ProvenanceIssue] = []
    for document in bundle.documents:
        issues.extend(_snapshot_issues(document, datasets_root))
    for article in bundle.articles:
        if article.document_id not in documents:
            issues.append(
                _issue(
                    "PROVENANCE_MISMATCH",
                    "ARTICLE",
                    article.id,
                    "article document binding does not exist",
                )
            )
        calculated = hashlib.sha256(article.content.encode("utf-8")).hexdigest()
        if calculated != article.content_hash:
            issues.append(
                _issue(
                    "HASH_MISMATCH",
                    "ARTICLE",
                    article.id,
                    "article content hash mismatch",
                )
            )
    _raise_if_issues(issues)


def validate_snapshot_integrity(
    document: LegalDocument,
    *,
    datasets_root: Path = DATASETS_ROOT,
) -> None:
    _raise_if_issues(_snapshot_issues(document, datasets_root))


def validate_provenance(
    article: LegalArticle,
    vector_metadata: Mapping[str, Any],
    *,
    document: LegalDocument,
) -> None:
    """Verify exact Article and Document identity in one vector metadata record."""

    expected = {
        "article_id": article.id,
        "document_id": article.document_id,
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
    issues: list[ProvenanceIssue] = []
    if article.document_id != document.id:
        issues.append(
            _issue(
                "PROVENANCE_MISMATCH",
                "ARTICLE",
                article.id,
                "article and document binding do not match",
            )
        )
    for field, expected_value in expected.items():
        actual = vector_metadata.get(field)
        if not isinstance(actual, str) or actual != expected_value:
            issues.append(
                _issue(
                    "PROVENANCE_MISMATCH",
                    "VECTOR",
                    article.id,
                    f"vector metadata field {field} does not match article",
                )
            )
    _raise_if_issues(issues)


class ProvenanceVectorStore(Protocol):
    @property
    def count(self) -> int: ...

    def get(self) -> dict[str, Any]: ...


def validate_vector_store_provenance(
    bundle: LegalDatasetBundle,
    store: ProvenanceVectorStore,
) -> None:
    """Verify every stored vector and reject missing or unknown Article IDs."""

    articles = {article.id: article for article in bundle.articles}
    documents = {document.id: document for document in bundle.documents}
    raw = store.get()
    ids = [str(value) for value in (raw.get("ids") or [])]
    metadatas = list(raw.get("metadatas") or [])
    stored_documents = list(raw.get("documents") or [])
    issues: list[ProvenanceIssue] = []

    if store.count != len(articles) or len(ids) != len(articles):
        issues.append(
            _issue(
                "PROVENANCE_MISMATCH",
                "VECTOR_INDEX",
                "legal_laws",
                "vector count does not match verified articles",
            )
        )
    if len(ids) != len(set(ids)):
        issues.append(
            _issue(
                "PROVENANCE_MISMATCH",
                "VECTOR_INDEX",
                "legal_laws",
                "vector index contains duplicate article ids",
            )
        )
    if len(ids) != len(metadatas) or len(ids) != len(stored_documents):
        issues.append(
            _issue(
                "PROVENANCE_MISMATCH",
                "VECTOR_INDEX",
                "legal_laws",
                "vector index record fields are incomplete",
            )
        )

    for record_id, raw_metadata, stored_content in zip(
        ids,
        metadatas,
        stored_documents,
    ):
        article = articles.get(record_id)
        if article is None:
            issues.append(
                _issue(
                    "PROVENANCE_MISMATCH",
                    "VECTOR",
                    record_id,
                    "vector references an unknown article id",
                )
            )
            continue
        document = documents.get(article.document_id)
        if document is None:
            issues.append(
                _issue(
                    "PROVENANCE_MISMATCH",
                    "VECTOR",
                    record_id,
                    "vector article has no source document",
                )
            )
            continue
        if not isinstance(raw_metadata, Mapping):
            issues.append(
                _issue(
                    "PROVENANCE_MISMATCH",
                    "VECTOR",
                    record_id,
                    "vector metadata is unavailable",
                )
            )
        else:
            try:
                validate_provenance(article, raw_metadata, document=document)
            except LegalProvenanceError as exc:
                issues.extend(exc.issues)
        if not isinstance(stored_content, str) or (
            hashlib.sha256(stored_content.encode("utf-8")).hexdigest()
            != article.content_hash
        ):
            issues.append(
                _issue(
                    "HASH_MISMATCH",
                    "VECTOR",
                    record_id,
                    "stored vector document hash does not match article",
                )
            )

    missing = sorted(set(articles) - set(ids))
    for article_id in missing:
        issues.append(
            _issue(
                "PROVENANCE_MISMATCH",
                "VECTOR",
                article_id,
                "verified article is missing from vector index",
            )
        )
    _raise_if_issues(issues)


def validate_retriever_provenance(
    article: LegalArticle,
    vector_metadata: Mapping[str, Any],
    result: object,
    *,
    document: LegalDocument,
) -> None:
    """Verify that a Retriever result still represents the indexed Article."""

    validate_provenance(article, vector_metadata, document=document)
    issues: list[ProvenanceIssue] = []
    expected = {
        "article_id": article.id,
        "law_name": article.law_name,
        "article_number": article.article_number,
    }
    for field, expected_value in expected.items():
        if getattr(result, field, None) != expected_value:
            issues.append(
                _issue(
                    "PROVENANCE_MISMATCH",
                    "RETRIEVER_RESULT",
                    article.id,
                    f"retriever field {field} does not match vector",
                )
            )
    content = getattr(result, "content", None)
    if not isinstance(content, str) or (
        hashlib.sha256(content.encode("utf-8")).hexdigest()
        != article.content_hash
    ):
        issues.append(
            _issue(
                "HASH_MISMATCH",
                "RETRIEVER_RESULT",
                article.id,
                "retriever content hash does not match article",
            )
        )
    result_metadata = getattr(result, "metadata", None)
    if not isinstance(result_metadata, Mapping):
        issues.append(
            _issue(
                "PROVENANCE_MISMATCH",
                "RETRIEVER_RESULT",
                article.id,
                "retriever metadata is unavailable",
            )
        )
    else:
        try:
            validate_provenance(article, result_metadata, document=document)
        except LegalProvenanceError as exc:
            issues.extend(exc.issues)
    _raise_if_issues(issues)


def validate_evidence_provenance(
    article: LegalArticle,
    evidence: object,
    *,
    document: LegalDocument,
) -> None:
    """Verify system-owned L# evidence against its versioned source objects."""

    expected = {
        "article_id": article.id,
        "document_id": document.id,
        "document_version": article.version,
        "law_name": article.law_name,
        "article_number": article.article_number,
        "category": article.category,
        "status": article.status,
        "effective_date": article.effective_date,
        "source": article.source,
        "source_url": article.source_url,
        "content_hash": article.content_hash,
    }
    issues = [
        _issue(
            "PROVENANCE_MISMATCH",
            "LEGAL_EVIDENCE",
            article.id,
            f"legal evidence field {field} does not match vector",
        )
        for field, expected_value in expected.items()
        if _value(evidence, field) != expected_value
    ]
    content = _value(evidence, "content")
    if not isinstance(content, str) or (
        hashlib.sha256(content.encode("utf-8")).hexdigest()
        != article.content_hash
    ):
        issues.append(
            _issue(
                "HASH_MISMATCH",
                "LEGAL_EVIDENCE",
                article.id,
                "legal evidence content hash does not match article",
            )
        )
    _raise_if_issues(issues)


def validate_citation_provenance(
    article: LegalArticle,
    vector_metadata: Mapping[str, Any],
    citation: object,
    *,
    document: LegalDocument,
) -> None:
    """Reject any LC# citation not reproducible from trusted vector metadata."""

    validate_provenance(article, vector_metadata, document=document)
    expected = {
        "article_id": article.id,
        "law_name": article.law_name,
        "article_number": article.article_number,
        "status": article.status,
        "effective_date": article.effective_date,
        "source": article.source,
        "version": article.version,
        "source_url": article.source_url,
        "content_hash": article.content_hash,
    }
    issues = [
        _issue(
            "PROVENANCE_MISMATCH",
            "LEGAL_CITATION",
            article.id,
            f"legal citation field {field} does not match vector",
        )
        for field, expected_value in expected.items()
        if _value(citation, field) != expected_value
    ]
    _raise_if_issues(issues)


def _snapshot_issues(
    document: LegalDocument,
    datasets_root: Path,
) -> list[ProvenanceIssue]:
    root = datasets_root.resolve()
    snapshot = (root / document.source_snapshot).resolve()
    if snapshot != root and root not in snapshot.parents:
        return [
            _issue(
                "PROVENANCE_MISMATCH",
                "LEGAL_DOCUMENT",
                document.id,
                "source snapshot escapes datasets root",
            )
        ]
    try:
        content = snapshot.read_bytes()
    except OSError:
        return [
            _issue(
                "HASH_MISMATCH",
                "LEGAL_DOCUMENT",
                document.id,
                "source snapshot is unavailable",
            )
        ]
    if hashlib.sha256(content).hexdigest() != document.content_hash:
        return [
            _issue(
                "HASH_MISMATCH",
                "LEGAL_DOCUMENT",
                document.id,
                "source snapshot hash mismatch",
            )
        ]
    return []


def _value(value: object, field: str) -> object:
    if isinstance(value, Mapping):
        return value.get(field)
    return getattr(value, field, None)


def _issue(
    code: str,
    object_type: str,
    object_id: str,
    message: str,
) -> ProvenanceIssue:
    return ProvenanceIssue(
        code=code,
        level="ERROR",
        object_type=object_type,
        object_id=object_id,
        message=message,
    )


def _raise_if_issues(issues: list[ProvenanceIssue]) -> None:
    if issues:
        raise LegalProvenanceError(tuple(issues))
