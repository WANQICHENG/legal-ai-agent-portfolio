"""Strict deterministic validation for offline Legal Knowledge data."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
import hashlib
from pathlib import Path
import re
from typing import Any, Mapping
from urllib.parse import urlparse

from .models import LegalArticle, LegalDatasetBundle, LegalDocument, LegalDocumentStatus
from .registry import resolve_dataset_path
from .schema import (
    LEGAL_ARTICLE_REQUIRED_FIELDS,
    LEGAL_ARTICLE_STATUSES,
    LEGAL_DOCUMENT_REQUIRED_FIELDS,
    LEGAL_DOCUMENT_STATUSES,
    SHA256_PATTERN,
    VERSION_PATTERN,
)


class LegalKnowledgeValidationError(ValueError):
    """Raised when registry or article data violates the declared schema."""


_VERSION_RE = re.compile(VERSION_PATTERN)
_SHA256_RE = re.compile(SHA256_PATTERN)


def _non_blank_strings(
    raw: Mapping[str, Any],
    fields: tuple[str, ...],
    *,
    entity: str,
) -> dict[str, str]:
    values: dict[str, str] = {}
    for field in fields:
        value = raw[field]
        if not isinstance(value, str) or not value.strip():
            raise LegalKnowledgeValidationError(
                f"{entity} field {field} must be a non-blank string"
            )
        values[field] = value.strip()
    return values


def _validate_date(value: str, field: str) -> None:
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise LegalKnowledgeValidationError(
            f"{field} must use YYYY-MM-DD"
        ) from exc


def _validate_version(value: str, field: str = "version") -> None:
    if _VERSION_RE.fullmatch(value) is None:
        raise LegalKnowledgeValidationError(
            f"{field} must use a dotted numeric version"
        )


def _validate_content_hash(value: str, field: str = "content_hash") -> None:
    if _SHA256_RE.fullmatch(value) is None:
        raise LegalKnowledgeValidationError(
            f"{field} must be a lowercase SHA-256 hex digest"
        )


def _validate_source_url(value: str, field: str = "source_url") -> None:
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise LegalKnowledgeValidationError(
            f"{field} must be an absolute HTTP(S) URL"
        )


def validate_document(
    payload: Mapping[str, Any] | LegalDocument,
) -> LegalDocument:
    raw: Mapping[str, Any] = (
        payload.to_dict() if isinstance(payload, LegalDocument) else payload
    )
    if not isinstance(raw, Mapping):
        raise LegalKnowledgeValidationError("legal document must be an object")

    expected = set(LEGAL_DOCUMENT_REQUIRED_FIELDS)
    missing = sorted(expected - set(raw))
    extra = sorted(set(raw) - expected)
    if missing:
        raise LegalKnowledgeValidationError(
            f"legal document missing required fields: {', '.join(missing)}"
        )
    if extra:
        raise LegalKnowledgeValidationError(
            f"legal document contains unsupported fields: {', '.join(extra)}"
        )

    required_strings = tuple(
        field
        for field in LEGAL_DOCUMENT_REQUIRED_FIELDS
        if field != "expiry_date"
    )
    values = _non_blank_strings(raw, required_strings, entity="legal document")
    expiry = raw["expiry_date"]
    if expiry is not None and (
        not isinstance(expiry, str) or not expiry.strip()
    ):
        raise LegalKnowledgeValidationError(
            "legal document expiry_date must be null or a non-blank date"
        )
    normalized_expiry = expiry.strip() if isinstance(expiry, str) else None

    if values["status"] not in LEGAL_DOCUMENT_STATUSES:
        raise LegalKnowledgeValidationError("legal document status is invalid")
    _validate_date(values["promulgation_date"], "promulgation_date")
    _validate_date(values["effective_date"], "effective_date")
    if normalized_expiry is not None:
        _validate_date(normalized_expiry, "expiry_date")
        if date.fromisoformat(normalized_expiry) < date.fromisoformat(
            values["effective_date"]
        ):
            raise LegalKnowledgeValidationError(
                "expiry_date must not precede effective_date"
            )
    if date.fromisoformat(values["effective_date"]) < date.fromisoformat(
        values["promulgation_date"]
    ):
        raise LegalKnowledgeValidationError(
            "effective_date must not precede promulgation_date"
        )
    _validate_version(values["version"])
    _validate_content_hash(values["content_hash"])
    _validate_source_url(values["source_url"])
    return LegalDocument(
        id=values["id"],
        title=values["title"],
        document_type=values["document_type"],
        document_number=values["document_number"],
        issuing_authority=values["issuing_authority"],
        jurisdiction=values["jurisdiction"],
        promulgation_date=values["promulgation_date"],
        effective_date=values["effective_date"],
        expiry_date=normalized_expiry,
        status=LegalDocumentStatus(values["status"]),
        source_url=values["source_url"],
        source_snapshot=values["source_snapshot"],
        content_hash=values["content_hash"],
        version=values["version"],
    )


def validate_article(payload: Mapping[str, Any] | LegalArticle) -> LegalArticle:
    raw: Mapping[str, Any] = (
        payload.to_dict() if isinstance(payload, LegalArticle) else payload
    )
    if not isinstance(raw, Mapping):
        raise LegalKnowledgeValidationError("legal article must be an object")

    expected = set(LEGAL_ARTICLE_REQUIRED_FIELDS)
    missing = sorted(expected - set(raw))
    extra = sorted(set(raw) - expected)
    if missing:
        raise LegalKnowledgeValidationError(
            f"legal article missing required fields: {', '.join(missing)}"
        )
    if extra:
        raise LegalKnowledgeValidationError(
            f"legal article contains unsupported fields: {', '.join(extra)}"
        )

    values = _non_blank_strings(
        raw,
        LEGAL_ARTICLE_REQUIRED_FIELDS,
        entity="legal article",
    )
    if values["status"] not in LEGAL_ARTICLE_STATUSES:
        allowed = ", ".join(sorted(LEGAL_ARTICLE_STATUSES))
        raise LegalKnowledgeValidationError(
            f"legal article status must be one of: {allowed}"
        )
    _validate_date(values["effective_date"], "legal article effective_date")
    _validate_version(values["version"])
    _validate_content_hash(values["content_hash"])
    _validate_source_url(values["source_url"])
    return LegalArticle(**values)


def _validate_dataset_parts(
    payload: Mapping[str, Any],
) -> tuple[tuple[LegalDocument, ...], tuple[LegalArticle, ...]]:
    if not isinstance(payload, Mapping):
        raise LegalKnowledgeValidationError("legal dataset must be an object")
    required = {
        "dataset_id",
        "version",
        "sample_only",
        "documents",
        "articles",
    }
    missing = sorted(required - set(payload))
    extra = sorted(set(payload) - required)
    if missing:
        raise LegalKnowledgeValidationError(
            f"legal dataset missing required fields: {', '.join(missing)}"
        )
    if extra:
        raise LegalKnowledgeValidationError(
            f"legal dataset contains unsupported fields: {', '.join(extra)}"
        )
    header = _non_blank_strings(
        payload,
        ("dataset_id", "version"),
        entity="legal dataset",
    )
    _validate_version(header["version"], "legal dataset version")
    if not isinstance(payload["sample_only"], bool):
        raise LegalKnowledgeValidationError(
            "legal dataset sample_only must be a boolean"
        )

    raw_documents = payload["documents"]
    if not isinstance(raw_documents, list) or not raw_documents:
        raise LegalKnowledgeValidationError(
            "legal dataset documents must be a non-empty array"
        )
    raw_articles = payload["articles"]
    if not isinstance(raw_articles, list) or not raw_articles:
        raise LegalKnowledgeValidationError(
            "legal dataset articles must be a non-empty array"
        )

    documents = tuple(validate_document(item) for item in raw_documents)
    articles = tuple(validate_article(item) for item in raw_articles)
    _reject_duplicate_ids(
        [document.id for document in documents],
        "legal dataset contains duplicate document ids",
    )
    _reject_duplicate_ids(
        [article.id for article in articles],
        "legal dataset contains duplicate article ids",
    )
    document_ids = {document.id for document in documents}
    unbound = sorted(
        article.id
        for article in articles
        if article.document_id not in document_ids
    )
    if unbound:
        raise LegalKnowledgeValidationError(
            "legal articles reference unknown document ids: "
            + ", ".join(unbound)
        )
    return documents, articles


def _reject_duplicate_ids(values: list[str], message: str) -> None:
    duplicates = sorted({value for value in values if values.count(value) > 1})
    if duplicates:
        raise LegalKnowledgeValidationError(
            f"{message}: {', '.join(duplicates)}"
        )


def validate_documents(
    payload: Mapping[str, Any],
) -> tuple[LegalDocument, ...]:
    documents, _ = _validate_dataset_parts(payload)
    return documents


def validate_dataset(payload: Mapping[str, Any]) -> tuple[LegalArticle, ...]:
    _, articles = _validate_dataset_parts(payload)
    return articles


def validate_registry(payload: Mapping[str, Any]) -> dict[str, object]:
    if not isinstance(payload, Mapping):
        raise LegalKnowledgeValidationError("legal registry must be an object")
    if set(payload) != {"version", "sources"}:
        raise LegalKnowledgeValidationError(
            "legal registry must contain only version and sources"
        )
    version = payload["version"]
    sources = payload["sources"]
    if not isinstance(version, str) or not version.strip():
        raise LegalKnowledgeValidationError(
            "legal registry version must be a non-blank string"
        )
    _validate_version(version.strip(), "legal registry version")
    if not isinstance(sources, list) or not sources:
        raise LegalKnowledgeValidationError(
            "legal registry sources must be a non-empty array"
        )

    normalized_sources: list[dict[str, object]] = []
    source_ids: list[str] = []
    required_source_fields = {"id", "name", "status", "articles"}
    for source in sources:
        if not isinstance(source, Mapping) or set(source) != required_source_fields:
            raise LegalKnowledgeValidationError(
                "legal registry source has invalid fields"
            )
        normalized: dict[str, object] = {}
        for field in ("id", "name", "status"):
            value = source[field]
            if not isinstance(value, str) or not value.strip():
                raise LegalKnowledgeValidationError(
                    f"legal registry source {field} must be non-blank"
                )
            normalized[field] = value.strip()
        if normalized["status"] not in LEGAL_ARTICLE_STATUSES:
            raise LegalKnowledgeValidationError(
                "legal registry source status is invalid"
            )
        article_paths = source["articles"]
        if not isinstance(article_paths, list) or not article_paths:
            raise LegalKnowledgeValidationError(
                "legal registry source articles must be a non-empty array"
            )
        normalized_paths = []
        for article_path in article_paths:
            if not isinstance(article_path, str) or not article_path.strip():
                raise LegalKnowledgeValidationError(
                    "legal registry article path must be non-blank"
                )
            try:
                resolve_dataset_path(article_path.strip())
            except ValueError as exc:
                raise LegalKnowledgeValidationError(str(exc)) from exc
            normalized_paths.append(article_path.strip())
        normalized["articles"] = normalized_paths
        source_ids.append(str(normalized["id"]))
        normalized_sources.append(normalized)

    duplicate_sources = sorted(
        {source_id for source_id in source_ids if source_ids.count(source_id) > 1}
    )
    if duplicate_sources:
        raise LegalKnowledgeValidationError(
            f"legal registry contains duplicate source ids: {', '.join(duplicate_sources)}"
        )
    return {"version": version.strip(), "sources": normalized_sources}


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    """Content-independent error emitted by the ingestion validation stage."""

    code: str
    level: str
    object_type: str
    object_id: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


class LegalDatasetPipelineError(LegalKnowledgeValidationError):
    """Raised with deterministic structured issues for invalid dataset bundles."""

    def __init__(self, issues: tuple[ValidationIssue, ...]) -> None:
        if not issues:
            raise ValueError("pipeline error requires at least one issue")
        self.issues = issues
        super().__init__(f"{issues[0].code}: {issues[0].message}")


def schema_validation_issue(
    message: str,
    *,
    object_type: str = "DATASET",
    object_id: str = "<unknown>",
) -> ValidationIssue:
    """Convert an existing schema failure without exposing source content."""

    return ValidationIssue(
        code="SCHEMA_VALIDATION",
        level="ERROR",
        object_type=object_type,
        object_id=object_id,
        message=message,
    )


def validate_bundle(
    bundle: LegalDatasetBundle,
    *,
    datasets_root: Path,
) -> LegalDatasetBundle:
    """Verify hashes, references and global uniqueness for parsed legal data."""

    issues: list[ValidationIssue] = []
    document_ids = [document.id for document in bundle.documents]
    article_ids = [article.id for article in bundle.articles]

    for duplicate in _duplicates(document_ids):
        issues.append(
            ValidationIssue(
                "DUPLICATE_DOCUMENT_ID",
                "ERROR",
                "DOCUMENT",
                duplicate,
                "duplicate document id",
            )
        )
    document_keys = [
        (document.document_number, document.version)
        for document in bundle.documents
    ]
    for document_number, version in _duplicates(document_keys):
        issues.append(
            ValidationIssue(
                "DUPLICATE_DOCUMENT_VERSION",
                "ERROR",
                "DOCUMENT",
                document_number,
                f"duplicate document number and version {version}",
            )
        )
    for duplicate in _duplicates(article_ids):
        issues.append(
            ValidationIssue(
                "DUPLICATE_ARTICLE_ID",
                "ERROR",
                "ARTICLE",
                duplicate,
                "duplicate article id",
            )
        )
    article_keys = [
        (article.document_id, article.article_number, article.version)
        for article in bundle.articles
    ]
    for document_id, article_number, version in _duplicates(article_keys):
        issues.append(
            ValidationIssue(
                "DUPLICATE_ARTICLE_VERSION",
                "ERROR",
                "ARTICLE",
                f"{document_id}:{article_number}",
                f"duplicate article number and version {version}",
            )
        )

    known_documents = set(document_ids)
    for article in bundle.articles:
        if article.document_id not in known_documents:
            issues.append(
                ValidationIssue(
                    "ORPHAN_ARTICLE",
                    "ERROR",
                    "ARTICLE",
                    article.id,
                    "article references an unknown document id",
                )
            )
        calculated = hashlib.sha256(article.content.encode("utf-8")).hexdigest()
        if calculated != article.content_hash:
            issues.append(
                ValidationIssue(
                    "HASH_MISMATCH",
                    "ERROR",
                    "ARTICLE",
                    article.id,
                    "content hash mismatch",
                )
            )

    root = datasets_root.resolve()
    for document in bundle.documents:
        snapshot = (root / document.source_snapshot).resolve()
        if snapshot != root and root not in snapshot.parents:
            issues.append(
                ValidationIssue(
                    "INVALID_SNAPSHOT_PATH",
                    "ERROR",
                    "DOCUMENT",
                    document.id,
                    "source snapshot escapes datasets root",
                )
            )
            continue
        try:
            snapshot_bytes = snapshot.read_bytes()
        except OSError:
            issues.append(
                ValidationIssue(
                    "SNAPSHOT_NOT_FOUND",
                    "ERROR",
                    "DOCUMENT",
                    document.id,
                    "source snapshot is unavailable",
                )
            )
            continue
        calculated = hashlib.sha256(snapshot_bytes).hexdigest()
        if calculated != document.content_hash:
            issues.append(
                ValidationIssue(
                    "HASH_MISMATCH",
                    "ERROR",
                    "DOCUMENT",
                    document.id,
                    "source snapshot hash mismatch",
                )
            )

    if issues:
        raise LegalDatasetPipelineError(tuple(issues))
    return bundle


def _duplicates(values: list[Any]) -> list[Any]:
    seen: set[Any] = set()
    duplicates: set[Any] = set()
    for value in values:
        if value in seen:
            duplicates.add(value)
        seen.add(value)
    return sorted(duplicates)
