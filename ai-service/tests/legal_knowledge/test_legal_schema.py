from __future__ import annotations

from copy import deepcopy

import pytest

from legal_knowledge.models import LegalArticle
from legal_knowledge.schema import (
    LEGAL_ARTICLE_JSON_SCHEMA,
    LEGAL_ARTICLE_REQUIRED_FIELDS,
)
from legal_knowledge.validator import (
    LegalKnowledgeValidationError,
    validate_article,
    validate_dataset,
    validate_registry,
)


def valid_article() -> dict[str, str]:
    return {
        "id": "sample-law-1",
        "law_name": "示例法律",
        "article_number": "第一条",
        "title": "示例条文",
        "content": "这是用于校验的数据。",
        "category": "contract",
        "status": "active",
        "effective_date": "2021-01-01",
        "source": "sample-only verified test fixture",
    }


def test_schema_declares_required_fields_and_status_enum() -> None:
    assert set(LEGAL_ARTICLE_JSON_SCHEMA["required"]) == set(
        LEGAL_ARTICLE_REQUIRED_FIELDS
    )
    status_schema = LEGAL_ARTICLE_JSON_SCHEMA["properties"]["status"]
    assert set(status_schema["enum"]) == {"active", "repealed", "unknown"}


def test_valid_article_can_be_validated() -> None:
    article = validate_article(valid_article())

    assert isinstance(article, LegalArticle)
    assert article.id == "sample-law-1"
    assert article.status == "active"


def test_missing_required_field_fails() -> None:
    payload = valid_article()
    del payload["content"]

    with pytest.raises(
        LegalKnowledgeValidationError,
        match="missing required fields: content",
    ):
        validate_article(payload)


def test_invalid_status_fails() -> None:
    payload = valid_article()
    payload["status"] = "draft"

    with pytest.raises(LegalKnowledgeValidationError, match="status must be"):
        validate_article(payload)


def test_blank_content_fails() -> None:
    payload = valid_article()
    payload["content"] = "   "

    with pytest.raises(LegalKnowledgeValidationError, match="content must be"):
        validate_article(payload)


def test_duplicate_article_ids_fail_dataset_validation() -> None:
    duplicate = deepcopy(valid_article())
    payload = {
        "dataset_id": "duplicate-test",
        "version": "1.0",
        "sample_only": True,
        "articles": [valid_article(), duplicate],
    }

    with pytest.raises(
        LegalKnowledgeValidationError,
        match="duplicate article ids: sample-law-1",
    ):
        validate_dataset(payload)

def test_registry_rejects_dataset_path_traversal() -> None:
    payload = {
        "version": "1.0",
        "sources": [
            {
                "id": "unsafe-source",
                "name": "Unsafe source",
                "status": "unknown",
                "articles": ["../outside.json"],
            }
        ],
    }

    with pytest.raises(
        LegalKnowledgeValidationError,
        match="escapes datasets root",
    ):
        validate_registry(payload)

