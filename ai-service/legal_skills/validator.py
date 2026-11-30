"""Strict deterministic validation for declarative Legal Skill JSON."""

from __future__ import annotations

import re
from typing import Any, Mapping

from .models import LegalSkill
from .schema import LEGAL_SKILL_REQUIRED_FIELDS, LEGAL_SKILL_STATUSES


_VERSION_PATTERN = re.compile(r"^[1-9][0-9]*\.[0-9]+(?:\.[0-9]+)?$")
_ALLOWED_OUTPUT_TYPES = frozenset(
    {"string", "number", "integer", "boolean", "array", "object", "null"}
)
_FORBIDDEN_DATA_FIELDS = frozenset(
    {"document_id", "user_id", "jwt", "token", "api_key", "prompt", "model_output"}
)


class LegalSkillValidationError(ValueError):
    """Raised when a Skill template violates the N5.1 data contract."""


def validate_skill(payload: Mapping[str, Any] | LegalSkill) -> LegalSkill:
    raw: Mapping[str, Any] = (
        payload.to_dict() if isinstance(payload, LegalSkill) else payload
    )
    if not isinstance(raw, Mapping):
        raise LegalSkillValidationError("legal skill must be an object")

    expected = set(LEGAL_SKILL_REQUIRED_FIELDS)
    actual = set(raw)
    missing = sorted(expected - actual)
    extra = sorted(actual - expected)
    if missing:
        raise LegalSkillValidationError(
            f"legal skill missing required fields: {', '.join(missing)}"
        )
    if extra:
        raise LegalSkillValidationError(
            f"legal skill contains unsupported fields: {', '.join(extra)}"
        )

    text_fields = ("skill_id", "name", "description", "category", "version", "status")
    strings: dict[str, str] = {}
    for field in text_fields:
        value = raw[field]
        if not isinstance(value, str) or not value.strip():
            raise LegalSkillValidationError(
                f"legal skill field {field} must be a non-blank string"
            )
        if value != value.strip():
            raise LegalSkillValidationError(
                f"legal skill field {field} must not contain outer whitespace"
            )
        strings[field] = value

    if _VERSION_PATTERN.fullmatch(strings["version"]) is None:
        raise LegalSkillValidationError(
            "legal skill version must use major.minor or major.minor.patch"
        )
    if strings["status"] not in LEGAL_SKILL_STATUSES:
        raise LegalSkillValidationError(
            "legal skill status must be active or inactive"
        )

    risk_dimensions = _string_array(raw["risk_dimensions"], "risk_dimensions")
    analysis_steps = _string_array(raw["analysis_steps"], "analysis_steps")
    required_evidence = _string_array(
        raw["required_evidence"],
        "required_evidence",
    )
    output_schema = validate_output_schema(raw["output_schema"])

    sample_only = raw["sample_only"]
    if not isinstance(sample_only, bool):
        raise LegalSkillValidationError(
            "legal skill sample_only must be a boolean"
        )

    return LegalSkill(
        **strings,
        risk_dimensions=risk_dimensions,
        analysis_steps=analysis_steps,
        required_evidence=required_evidence,
        output_schema=output_schema,
        sample_only=sample_only,
    )


def validate_output_schema(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, Mapping):
        raise LegalSkillValidationError("output_schema must be an object")
    allowed = {"type", "properties", "required", "additionalProperties"}
    missing = {"type", "properties"} - set(payload)
    extra = set(payload) - allowed
    if missing:
        raise LegalSkillValidationError(
            f"output_schema missing required fields: {', '.join(sorted(missing))}"
        )
    if extra:
        raise LegalSkillValidationError(
            f"output_schema contains unsupported fields: {', '.join(sorted(extra))}"
        )
    if payload["type"] != "object":
        raise LegalSkillValidationError("output_schema type must be object")

    properties = payload["properties"]
    if not isinstance(properties, Mapping) or not properties:
        raise LegalSkillValidationError(
            "output_schema properties must be a non-empty object"
        )
    normalized_properties: dict[str, Any] = {}
    for name, property_schema in properties.items():
        if not isinstance(name, str) or not name.strip() or name != name.strip():
            raise LegalSkillValidationError(
                "output_schema property names must be non-blank strings"
            )
        if name.lower() in _FORBIDDEN_DATA_FIELDS:
            raise LegalSkillValidationError(
                f"output_schema property is forbidden: {name}"
            )
        normalized_properties[name] = _validate_property_schema(
            property_schema,
            f"output_schema.properties.{name}",
        )

    required = payload.get("required", [])
    if not isinstance(required, list) or any(
        not isinstance(item, str) or not item.strip() for item in required
    ):
        raise LegalSkillValidationError(
            "output_schema required must be an array of non-blank strings"
        )
    if len(required) != len(set(required)):
        raise LegalSkillValidationError(
            "output_schema required must not contain duplicates"
        )
    unknown_required = sorted(set(required) - set(normalized_properties))
    if unknown_required:
        raise LegalSkillValidationError(
            "output_schema required references unknown properties: "
            + ", ".join(unknown_required)
        )

    additional = payload.get("additionalProperties", False)
    if not isinstance(additional, bool):
        raise LegalSkillValidationError(
            "output_schema additionalProperties must be a boolean"
        )
    return {
        "type": "object",
        "properties": normalized_properties,
        "required": list(required),
        "additionalProperties": additional,
    }


def _validate_property_schema(payload: Any, path: str) -> dict[str, Any]:
    if not isinstance(payload, Mapping):
        raise LegalSkillValidationError(f"{path} must be an object")
    allowed = {"type", "items", "properties", "required", "additionalProperties"}
    extra = set(payload) - allowed
    if extra:
        raise LegalSkillValidationError(
            f"{path} contains unsupported fields: {', '.join(sorted(extra))}"
        )
    value_type = payload.get("type")
    if value_type not in _ALLOWED_OUTPUT_TYPES:
        raise LegalSkillValidationError(f"{path}.type is invalid")

    normalized: dict[str, Any] = {"type": value_type}
    if value_type == "array":
        if "items" not in payload:
            raise LegalSkillValidationError(f"{path}.items is required")
        normalized["items"] = _validate_property_schema(
            payload["items"],
            f"{path}.items",
        )
    elif value_type == "object":
        nested = {
            "type": "object",
            "properties": payload.get("properties"),
            "required": payload.get("required", []),
            "additionalProperties": payload.get("additionalProperties", False),
        }
        normalized = validate_output_schema(nested)
    elif set(payload) != {"type"}:
        raise LegalSkillValidationError(
            f"{path} only supports type for scalar fields"
        )
    return normalized


def _string_array(payload: Any, field: str) -> tuple[str, ...]:
    if not isinstance(payload, list) or not payload:
        raise LegalSkillValidationError(
            f"legal skill {field} must be a non-empty array"
        )
    if any(
        not isinstance(item, str)
        or not item.strip()
        or item != item.strip()
        for item in payload
    ):
        raise LegalSkillValidationError(
            f"legal skill {field} must contain non-blank strings"
        )
    if len(payload) != len(set(payload)):
        raise LegalSkillValidationError(
            f"legal skill {field} must not contain duplicates"
        )
    return tuple(payload)
