"""Dependency-free JSON Schema declarations for Legal Knowledge datasets."""

from __future__ import annotations


LEGAL_ARTICLE_REQUIRED_FIELDS = (
    "id",
    "law_name",
    "article_number",
    "title",
    "content",
    "category",
    "status",
    "effective_date",
    "source",
)

LEGAL_ARTICLE_STATUSES = frozenset({"active", "repealed", "unknown"})

LEGAL_ARTICLE_JSON_SCHEMA: dict[str, object] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "$id": "https://legal-ai-agent.local/schemas/legal-article-v1.json",
    "title": "LegalArticle",
    "type": "object",
    "additionalProperties": False,
    "required": list(LEGAL_ARTICLE_REQUIRED_FIELDS),
    "properties": {
        "id": {"type": "string", "minLength": 1},
        "law_name": {"type": "string", "minLength": 1},
        "article_number": {"type": "string", "minLength": 1},
        "title": {"type": "string", "minLength": 1},
        "content": {"type": "string", "minLength": 1},
        "category": {"type": "string", "minLength": 1},
        "status": {
            "type": "string",
            "enum": sorted(LEGAL_ARTICLE_STATUSES),
        },
        "effective_date": {"type": "string", "format": "date"},
        "source": {"type": "string", "minLength": 1},
    },
}

LEGAL_DATASET_JSON_SCHEMA: dict[str, object] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "LegalArticleDataset",
    "type": "object",
    "additionalProperties": False,
    "required": ["dataset_id", "version", "sample_only", "articles"],
    "properties": {
        "dataset_id": {"type": "string", "minLength": 1},
        "version": {"type": "string", "minLength": 1},
        "sample_only": {"type": "boolean"},
        "articles": {
            "type": "array",
            "minItems": 1,
            "items": LEGAL_ARTICLE_JSON_SCHEMA,
        },
    },
}
