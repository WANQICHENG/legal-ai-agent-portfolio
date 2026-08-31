from __future__ import annotations

from copy import deepcopy

import pytest

from legal_knowledge.models import (
    LegalArticle,
    LegalDocument,
    LegalDocumentStatus,
)
from legal_knowledge.schema import (
    LEGAL_ARTICLE_JSON_SCHEMA,
    LEGAL_ARTICLE_REQUIRED_FIELDS,
    LEGAL_DOCUMENT_JSON_SCHEMA,
    LEGAL_DOCUMENT_REQUIRED_FIELDS,
)
from legal_knowledge.validator import (
    LegalKnowledgeValidationError,
    validate_article,
    validate_dataset,
    validate_document,
    validate_registry,
)

ARTICLE_HASH = "0ac6648013b54a3bc174516a4c4a12216053afd666168e6e207f6b3182c26b1b"
DOCUMENT_HASH = "64b87be9d5aba37e96ef394f65ecad32785e689bb2bed300c21b3cfcce81f002"


def valid_document() -> dict[str, str | None]:
    return {
        "id": "sample-document-1",
        "title": "示例法律",
        "document_type": "law",
        "document_number": "sample-001",
        "issuing_authority": "sample-only authority",
        "jurisdiction": "CN",
        "promulgation_date": "2020-05-28",
        "effective_date": "2021-01-01",
        "expiry_date": None,
        "status": "EFFECTIVE",
        "source_url": "https://example.invalid/legal/sample-001",
        "source_snapshot": "sample-only snapshot",
        "content_hash": DOCUMENT_HASH,
        "version": "1.0",
    }


def valid_article() -> dict[str, str]:
    return {
        "id": "sample-law-1",
        "document_id": "sample-document-1",
        "law_name": "示例法律",
        "article_number": "第一条",
        "article_title": "示例条文",
        "content": "这是用于校验的数据。",
        "category": "contract",
        "status": "active",
        "effective_date": "2021-01-01",
        "version": "1.0",
        "content_hash": ARTICLE_HASH,
        "source_url": "https://example.invalid/legal/sample-001#article-1",
        "source": "sample-only verified test fixture",
    }


def valid_dataset() -> dict[str, object]:
    return {
        "dataset_id": "schema-test",
        "version": "2.0",
        "sample_only": True,
        "documents": [valid_document()],
        "articles": [valid_article()],
    }


def test_schemas_declare_required_fields_and_status_enums() -> None:
    assert set(LEGAL_DOCUMENT_JSON_SCHEMA["required"]) == set(
        LEGAL_DOCUMENT_REQUIRED_FIELDS
    )
    assert set(LEGAL_ARTICLE_JSON_SCHEMA["required"]) == set(
        LEGAL_ARTICLE_REQUIRED_FIELDS
    )
    document_status = LEGAL_DOCUMENT_JSON_SCHEMA["properties"]["status"]
    article_status = LEGAL_ARTICLE_JSON_SCHEMA["properties"]["status"]
    assert set(document_status["enum"]) == {
        "EFFECTIVE",
        "AMENDED",
        "REPEALED",
        "UNKNOWN",
    }
    assert set(article_status["enum"]) == {"active", "repealed", "unknown"}


def test_valid_document_and_article_can_be_validated() -> None:
    document = validate_document(valid_document())
    article = validate_article(valid_article())

    assert isinstance(document, LegalDocument)
    assert document.status is LegalDocumentStatus.EFFECTIVE
    assert isinstance(article, LegalArticle)
    assert article.document_id == document.id
    assert article.title == article.article_title
    assert article.version == "1.0"


@pytest.mark.parametrize("field", ["title", "source_url"])
def test_missing_document_title_or_source_fails(field: str) -> None:
    payload = valid_document()
    del payload[field]

    with pytest.raises(
        LegalKnowledgeValidationError,
        match=f"missing required fields: {field}",
    ):
        validate_document(payload)


def test_invalid_document_status_fails() -> None:
    payload = valid_document()
    payload["status"] = "ACTIVE"

    with pytest.raises(
        LegalKnowledgeValidationError,
        match="document status is invalid",
    ):
        validate_document(payload)


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("version", "v1", "version must use"),
        ("effective_date", "2021/01/01", "effective_date must use"),
        ("source_url", "file:///tmp/law.json", "absolute HTTP"),
        ("content_hash", "not-a-hash", "SHA-256"),
    ],
)
def test_invalid_document_provenance_fails(
    field: str,
    value: str,
    message: str,
) -> None:
    payload = valid_document()
    payload[field] = value

    with pytest.raises(LegalKnowledgeValidationError, match=message):
        validate_document(payload)


@pytest.mark.parametrize("field", ["document_id", "article_number", "content"])
def test_blank_required_article_fields_fail(field: str) -> None:
    payload = valid_article()
    payload[field] = " "

    with pytest.raises(
        LegalKnowledgeValidationError,
        match=f"{field} must be",
    ):
        validate_article(payload)


def test_invalid_article_version_source_or_hash_fails() -> None:
    for field, value, message in (
        ("version", "latest", "version must use"),
        ("source_url", "relative/path", "absolute HTTP"),
        ("content_hash", "ABC", "SHA-256"),
    ):
        with pytest.raises(
            LegalKnowledgeValidationError,
            match=message,
        ):
            payload = valid_article()
            payload[field] = value
            validate_article(payload)


def test_duplicate_article_ids_fail_dataset_validation() -> None:
    duplicate = deepcopy(valid_article())
    payload = valid_dataset()
    payload["articles"] = [valid_article(), duplicate]

    with pytest.raises(
        LegalKnowledgeValidationError,
        match="duplicate article ids: sample-law-1",
    ):
        validate_dataset(payload)


def test_article_must_bind_existing_document() -> None:
    payload = valid_dataset()
    article = valid_article()
    article["document_id"] = "missing-document"
    payload["articles"] = [article]

    with pytest.raises(
        LegalKnowledgeValidationError,
        match="reference unknown document ids",
    ):
        validate_dataset(payload)


def test_registry_rejects_dataset_path_traversal() -> None:
    payload = {
        "version": "2.0",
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
