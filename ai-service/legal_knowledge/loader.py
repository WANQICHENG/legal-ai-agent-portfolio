"""JSON loaders for the local, explicitly registered Legal Knowledge dataset."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .models import LegalArticle, LegalDocument
from .registry import REGISTRY_PATH, SAMPLE_CIVIL_CODE_PATH
from .validator import (
    validate_dataset,
    validate_documents,
    validate_registry,
)


class LegalKnowledgeLoadError(ValueError):
    """Raised when a Legal Knowledge JSON file cannot be read or decoded."""


def load_registry(path: Path = REGISTRY_PATH) -> dict[str, object]:
    payload = _load_json(path)
    return validate_registry(payload)


def load_articles(path: Path = SAMPLE_CIVIL_CODE_PATH) -> tuple[LegalArticle, ...]:
    payload = _load_json(path)
    return validate_dataset(payload)


def load_documents(
    path: Path = SAMPLE_CIVIL_CODE_PATH,
) -> tuple[LegalDocument, ...]:
    payload = _load_json(path)
    return validate_documents(payload)


def _load_json(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise LegalKnowledgeLoadError(
            f"cannot read legal knowledge file: {path.name}"
        ) from exc
    except json.JSONDecodeError as exc:
        raise LegalKnowledgeLoadError(
            f"invalid JSON in legal knowledge file: {path.name}"
        ) from exc
    if not isinstance(payload, dict):
        raise LegalKnowledgeLoadError(
            f"legal knowledge file must contain an object: {path.name}"
        )
    return payload
