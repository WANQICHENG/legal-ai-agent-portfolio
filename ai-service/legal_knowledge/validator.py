"""Strict deterministic validation for offline Legal Knowledge data."""

from __future__ import annotations

from datetime import date
from typing import Any, Mapping

from .models import LegalArticle
from .registry import resolve_dataset_path
from .schema import LEGAL_ARTICLE_REQUIRED_FIELDS, LEGAL_ARTICLE_STATUSES


class LegalKnowledgeValidationError(ValueError):
    """Raised when registry or article data violates the declared schema."""


def validate_article(payload: Mapping[str, Any] | LegalArticle) -> LegalArticle:
    raw: Mapping[str, Any] = (
        payload.to_dict() if isinstance(payload, LegalArticle) else payload
    )
    if not isinstance(raw, Mapping):
        raise LegalKnowledgeValidationError("legal article must be an object")

    expected = set(LEGAL_ARTICLE_REQUIRED_FIELDS)
    actual = set(raw)
    missing = sorted(expected - actual)
    extra = sorted(actual - expected)
    if missing:
        raise LegalKnowledgeValidationError(
            f"legal article missing required fields: {', '.join(missing)}"
        )
    if extra:
        raise LegalKnowledgeValidationError(
            f"legal article contains unsupported fields: {', '.join(extra)}"
        )

    values: dict[str, str] = {}
    for field in LEGAL_ARTICLE_REQUIRED_FIELDS:
        value = raw[field]
        if not isinstance(value, str) or not value.strip():
            raise LegalKnowledgeValidationError(
                f"legal article field {field} must be a non-blank string"
            )
        values[field] = value.strip()

    if values["status"] not in LEGAL_ARTICLE_STATUSES:
        allowed = ", ".join(sorted(LEGAL_ARTICLE_STATUSES))
        raise LegalKnowledgeValidationError(
            f"legal article status must be one of: {allowed}"
        )
    try:
        date.fromisoformat(values["effective_date"])
    except ValueError as exc:
        raise LegalKnowledgeValidationError(
            "legal article effective_date must use YYYY-MM-DD"
        ) from exc

    return LegalArticle(**values)


def validate_dataset(payload: Mapping[str, Any]) -> tuple[LegalArticle, ...]:
    if not isinstance(payload, Mapping):
        raise LegalKnowledgeValidationError("legal dataset must be an object")
    required = {"dataset_id", "version", "sample_only", "articles"}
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
    for field in ("dataset_id", "version"):
        value = payload[field]
        if not isinstance(value, str) or not value.strip():
            raise LegalKnowledgeValidationError(
                f"legal dataset field {field} must be a non-blank string"
            )
    if not isinstance(payload["sample_only"], bool):
        raise LegalKnowledgeValidationError(
            "legal dataset sample_only must be a boolean"
        )
    raw_articles = payload["articles"]
    if not isinstance(raw_articles, list) or not raw_articles:
        raise LegalKnowledgeValidationError(
            "legal dataset articles must be a non-empty array"
        )

    articles = tuple(validate_article(item) for item in raw_articles)
    ids = [article.id for article in articles]
    duplicates = sorted({article_id for article_id in ids if ids.count(article_id) > 1})
    if duplicates:
        raise LegalKnowledgeValidationError(
            f"legal dataset contains duplicate article ids: {', '.join(duplicates)}"
        )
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
