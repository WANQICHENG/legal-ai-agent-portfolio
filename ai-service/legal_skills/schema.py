"""Dependency-free JSON Schema declaration for Legal Skill templates."""

from __future__ import annotations


LEGAL_SKILL_REQUIRED_FIELDS = (
    "skill_id",
    "name",
    "description",
    "category",
    "version",
    "status",
    "risk_dimensions",
    "analysis_steps",
    "required_evidence",
    "output_schema",
    "sample_only",
)

LEGAL_SKILL_STATUSES = frozenset({"active", "inactive"})

LEGAL_SKILL_JSON_SCHEMA: dict[str, object] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "$id": "https://legal-ai-agent.local/schemas/legal-skill-v1.json",
    "title": "LegalSkill",
    "type": "object",
    "additionalProperties": False,
    "required": list(LEGAL_SKILL_REQUIRED_FIELDS),
    "properties": {
        "skill_id": {"type": "string", "minLength": 1},
        "name": {"type": "string", "minLength": 1},
        "description": {"type": "string", "minLength": 1},
        "category": {"type": "string", "minLength": 1},
        "version": {
            "type": "string",
            "pattern": "^[1-9][0-9]*\\.[0-9]+(?:\\.[0-9]+)?$",
        },
        "status": {
            "type": "string",
            "enum": sorted(LEGAL_SKILL_STATUSES),
        },
        "risk_dimensions": {
            "type": "array",
            "minItems": 1,
            "items": {"type": "string", "minLength": 1},
        },
        "analysis_steps": {
            "type": "array",
            "minItems": 1,
            "items": {"type": "string", "minLength": 1},
        },
        "required_evidence": {
            "type": "array",
            "minItems": 1,
            "items": {"type": "string", "minLength": 1},
        },
        "output_schema": {"type": "object"},
        "sample_only": {"type": "boolean"},
    },
}
