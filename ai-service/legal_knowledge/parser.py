"""Deterministic parser for verified, versioned Legal Knowledge datasets."""

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any, Mapping, Sequence

from .loader import load_registry
from .models import LegalArticle, LegalDatasetBundle, LegalDocument
from .registry import DATASETS_ROOT, resolve_dataset_path
from .schema import VERSION_PATTERN
from .validator import (
    LegalDatasetPipelineError,
    LegalKnowledgeValidationError,
    ValidationIssue,
    schema_validation_issue,
    validate_article,
    validate_bundle,
    validate_document,
)


_DATASET_FIELDS = {
    "dataset_id",
    "version",
    "sample_only",
    "documents",
    "articles",
}
_VERSION_RE = re.compile(VERSION_PATTERN)


def parse_dataset_file(
    path: Path,
    *,
    datasets_root: Path = DATASETS_ROOT,
) -> LegalDatasetBundle:
    """Parse one dataset using object IDs from its payload, never its filename."""

    payload = _read_payload(path)
    return _parse_payload(payload, datasets_root=datasets_root)


def parse_dataset_files(
    paths: Sequence[Path],
    *,
    datasets_root: Path = DATASETS_ROOT,
) -> LegalDatasetBundle:
    """Parse one or more files and enforce uniqueness across the whole batch."""

    if not paths:
        raise LegalDatasetPipelineError(
            (
                ValidationIssue(
                    "EMPTY_DATASET_BATCH",
                    "ERROR",
                    "DATASET",
                    "<batch>",
                    "at least one dataset file is required",
                ),
            )
        )
    bundles = [
        parse_dataset_file(Path(path), datasets_root=datasets_root)
        for path in paths
    ]
    merged = LegalDatasetBundle(
        documents=tuple(
            document for bundle in bundles for document in bundle.documents
        ),
        articles=tuple(article for bundle in bundles for article in bundle.articles),
    )
    return validate_bundle(merged, datasets_root=datasets_root)


def parse_registered_datasets() -> LegalDatasetBundle:
    """Parse every dataset path declared by the local validated registry."""

    registry = load_registry()
    paths = [
        resolve_dataset_path(str(relative_path))
        for source in registry["sources"]
        for relative_path in source["articles"]
    ]
    return parse_dataset_files(paths)


def _read_payload(path: Path) -> Mapping[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise LegalDatasetPipelineError(
            (
                ValidationIssue(
                    "DATASET_READ_ERROR",
                    "ERROR",
                    "DATASET",
                    "<unknown>",
                    "dataset file cannot be read",
                ),
            )
        ) from exc
    except json.JSONDecodeError as exc:
        raise LegalDatasetPipelineError(
            (
                ValidationIssue(
                    "INVALID_JSON",
                    "ERROR",
                    "DATASET",
                    "<unknown>",
                    "dataset file contains invalid JSON",
                ),
            )
        ) from exc
    if not isinstance(payload, Mapping):
        raise LegalDatasetPipelineError(
            (
                ValidationIssue(
                    "SCHEMA_VALIDATION",
                    "ERROR",
                    "DATASET",
                    "<unknown>",
                    "legal dataset must be an object",
                ),
            )
        )
    return payload


def _parse_payload(
    payload: Mapping[str, Any],
    *,
    datasets_root: Path,
) -> LegalDatasetBundle:
    dataset_id = _safe_id(payload.get("dataset_id"), "DATASET")
    issues = _validate_header(payload, dataset_id)
    documents: list[LegalDocument] = []
    articles: list[LegalArticle] = []

    raw_documents = payload.get("documents")
    if isinstance(raw_documents, list):
        for raw in raw_documents:
            try:
                documents.append(validate_document(raw))
            except LegalKnowledgeValidationError as exc:
                issues.append(
                    schema_validation_issue(
                        str(exc),
                        object_type="DOCUMENT",
                        object_id=_mapping_id(raw, "<unknown>"),
                    )
                )

    raw_articles = payload.get("articles")
    if isinstance(raw_articles, list):
        for raw in raw_articles:
            try:
                articles.append(validate_article(raw))
            except LegalKnowledgeValidationError as exc:
                issues.append(
                    schema_validation_issue(
                        str(exc),
                        object_type="ARTICLE",
                        object_id=_mapping_id(raw, "<unknown>"),
                    )
                )

    if issues:
        raise LegalDatasetPipelineError(tuple(issues))

    bundle = LegalDatasetBundle(
        documents=tuple(documents),
        articles=tuple(articles),
    )
    return validate_bundle(bundle, datasets_root=datasets_root)


def _validate_header(
    payload: Mapping[str, Any],
    dataset_id: str,
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    missing = sorted(_DATASET_FIELDS - set(payload))
    extra = sorted(set(payload) - _DATASET_FIELDS)
    if missing:
        issues.append(
            schema_validation_issue(
                "legal dataset missing required fields: " + ", ".join(missing),
                object_id=dataset_id,
            )
        )
    if extra:
        issues.append(
            schema_validation_issue(
                "legal dataset contains unsupported fields: " + ", ".join(extra),
                object_id=dataset_id,
            )
        )

    version = payload.get("version")
    if not isinstance(version, str) or _VERSION_RE.fullmatch(version.strip()) is None:
        issues.append(
            schema_validation_issue(
                "legal dataset version must use a dotted numeric version",
                object_id=dataset_id,
            )
        )
    if not isinstance(payload.get("sample_only"), bool):
        issues.append(
            schema_validation_issue(
                "legal dataset sample_only must be a boolean",
                object_id=dataset_id,
            )
        )
    for field in ("documents", "articles"):
        value = payload.get(field)
        if not isinstance(value, list) or not value:
            issues.append(
                schema_validation_issue(
                    f"legal dataset {field} must be a non-empty array",
                    object_id=dataset_id,
                )
            )
    return issues


def _safe_id(value: object, fallback: str) -> str:
    if isinstance(value, str) and value.strip():
        return value.strip()
    return fallback


def _mapping_id(value: object, fallback: str) -> str:
    if isinstance(value, Mapping):
        return _safe_id(value.get("id"), fallback)
    return fallback
