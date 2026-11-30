"""Dependency-free JSON Schema declarations for Legal Knowledge datasets."""

from __future__ import annotations


VERSION_PATTERN = r"^[0-9]+\.[0-9]+(?:\.[0-9]+)?(?:[-+][0-9A-Za-z.-]+)?$"
SHA256_PATTERN = r"^[0-9a-f]{64}$"
SOURCE_URL_PATTERN = r"^https?://[^\s]+$"

LEGAL_DOCUMENT_STATUSES = frozenset(
    {"EFFECTIVE", "AMENDED", "REPEALED", "UNKNOWN"}
)
LEGAL_ARTICLE_STATUSES = frozenset({"active", "repealed", "unknown"})

LEGAL_DOCUMENT_REQUIRED_FIELDS = (
    "id",
    "title",
    "document_type",
    "document_number",
    "issuing_authority",
    "jurisdiction",
    "promulgation_date",
    "effective_date",
    "expiry_date",
    "status",
    "source_url",
    "source_snapshot",
    "content_hash",
    "version",
)

LEGAL_ARTICLE_REQUIRED_FIELDS = (
    "id",
    "document_id",
    "law_name",
    "article_number",
    "article_title",
    "content",
    "category",
    "status",
    "effective_date",
    "version",
    "content_hash",
    "source_url",
    "source",
)

LEGAL_DOCUMENT_JSON_SCHEMA: dict[str, object] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "$id": "https://legal-ai-agent.local/schemas/legal-document-v2.json",
    "title": "LegalDocument",
    "type": "object",
    "additionalProperties": False,
    "required": list(LEGAL_DOCUMENT_REQUIRED_FIELDS),
    "properties": {
        "id": {"type": "string", "minLength": 1},
        "title": {"type": "string", "minLength": 1},
        "document_type": {"type": "string", "minLength": 1},
        "document_number": {"type": "string", "minLength": 1},
        "issuing_authority": {"type": "string", "minLength": 1},
        "jurisdiction": {"type": "string", "minLength": 1},
        "promulgation_date": {"type": "string", "format": "date"},
        "effective_date": {"type": "string", "format": "date"},
        "expiry_date": {
            "anyOf": [
                {"type": "string", "format": "date"},
                {"type": "null"},
            ]
        },
        "status": {
            "type": "string",
            "enum": sorted(LEGAL_DOCUMENT_STATUSES),
        },
        "source_url": {
            "type": "string",
            "pattern": SOURCE_URL_PATTERN,
        },
        "source_snapshot": {"type": "string", "minLength": 1},
        "content_hash": {"type": "string", "pattern": SHA256_PATTERN},
        "version": {"type": "string", "pattern": VERSION_PATTERN},
    },
}

LEGAL_ARTICLE_JSON_SCHEMA: dict[str, object] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "$id": "https://legal-ai-agent.local/schemas/legal-article-v2.json",
    "title": "LegalArticle",
    "type": "object",
    "additionalProperties": False,
    "required": list(LEGAL_ARTICLE_REQUIRED_FIELDS),
    "properties": {
        "id": {"type": "string", "minLength": 1},
        "document_id": {"type": "string", "minLength": 1},
        "law_name": {"type": "string", "minLength": 1},
        "article_number": {"type": "string", "minLength": 1},
        "article_title": {"type": "string", "minLength": 1},
        "content": {"type": "string", "minLength": 1},
        "category": {"type": "string", "minLength": 1},
        "status": {
            "type": "string",
            "enum": sorted(LEGAL_ARTICLE_STATUSES),
        },
        "effective_date": {"type": "string", "format": "date"},
        "version": {"type": "string", "pattern": VERSION_PATTERN},
        "content_hash": {"type": "string", "pattern": SHA256_PATTERN},
        "source_url": {
            "type": "string",
            "pattern": SOURCE_URL_PATTERN,
        },
        "source": {"type": "string", "minLength": 1},
    },
}

LEGAL_DATASET_JSON_SCHEMA: dict[str, object] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "VersionedLegalKnowledgeDataset",
    "type": "object",
    "additionalProperties": False,
    "required": [
        "dataset_id",
        "version",
        "sample_only",
        "documents",
        "articles",
    ],
    "properties": {
        "dataset_id": {"type": "string", "minLength": 1},
        "version": {"type": "string", "pattern": VERSION_PATTERN},
        "sample_only": {"type": "boolean"},
        "documents": {
            "type": "array",
            "minItems": 1,
            "items": LEGAL_DOCUMENT_JSON_SCHEMA,
        },
        "articles": {
            "type": "array",
            "minItems": 1,
            "items": LEGAL_ARTICLE_JSON_SCHEMA,
        },
    },
}
