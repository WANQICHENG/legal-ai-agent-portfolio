from __future__ import annotations

from copy import deepcopy

import pytest

from legal_skills.models import LegalSkill
from legal_skills.schema import (
    LEGAL_SKILL_JSON_SCHEMA,
    LEGAL_SKILL_REQUIRED_FIELDS,
)
from legal_skills.validator import (
    LegalSkillValidationError,
    validate_skill,
)


def valid_skill() -> dict[str, object]:
    return {
        "skill_id": "sample_review",
        "name": "示例审查",
        "description": "仅用于测试的配置模板。",
        "category": "sample",
        "version": "1.0",
        "status": "active",
        "risk_dimensions": ["dimension_one"],
        "analysis_steps": ["定位相关条款"],
        "required_evidence": ["contract_clause"],
        "output_schema": {
            "type": "object",
            "properties": {
                "summary": {"type": "string"},
                "issues": {
                    "type": "array",
                    "items": {"type": "string"},
                },
            },
            "required": ["summary", "issues"],
            "additionalProperties": False,
        },
        "sample_only": True,
    }


def test_schema_declares_required_fields_and_status_enum() -> None:
    assert set(LEGAL_SKILL_JSON_SCHEMA["required"]) == set(
        LEGAL_SKILL_REQUIRED_FIELDS
    )
    status_schema = LEGAL_SKILL_JSON_SCHEMA["properties"]["status"]
    assert set(status_schema["enum"]) == {"active", "inactive"}


def test_valid_skill_schema_loads_as_pure_data_model() -> None:
    skill = validate_skill(valid_skill())

    assert isinstance(skill, LegalSkill)
    assert skill.skill_id == "sample_review"
    assert skill.version == "1.0"
    assert skill.required_evidence == ("contract_clause",)
    assert skill.sample_only is True


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("skill_id", "", "skill_id must be a non-blank string"),
        ("category", " ", "category must be a non-blank string"),
        ("version", "v1", "version must use"),
        ("status", "draft", "status must be active or inactive"),
        ("required_evidence", "contract_clause", "must be a non-empty array"),
    ],
)
def test_invalid_skill_fields_fail_explicitly(
    field: str,
    value: object,
    message: str,
) -> None:
    payload = valid_skill()
    payload[field] = value

    with pytest.raises(LegalSkillValidationError, match=message):
        validate_skill(payload)


def test_missing_field_and_unsupported_field_fail_without_repair() -> None:
    missing = valid_skill()
    del missing["description"]
    with pytest.raises(
        LegalSkillValidationError,
        match="missing required fields: description",
    ):
        validate_skill(missing)

    extra = valid_skill()
    extra["document_id"] = "forbidden"
    with pytest.raises(
        LegalSkillValidationError,
        match="unsupported fields: document_id",
    ):
        validate_skill(extra)


def test_invalid_output_schema_fails() -> None:
    payload = valid_skill()
    payload["output_schema"] = {
        "type": "object",
        "properties": {
            "summary": {"type": "unsupported"},
        },
    }

    with pytest.raises(LegalSkillValidationError, match="type is invalid"):
        validate_skill(payload)


def test_output_schema_rejects_sensitive_runtime_fields() -> None:
    payload = deepcopy(valid_skill())
    payload["output_schema"]["properties"]["user_id"] = {"type": "string"}

    with pytest.raises(
        LegalSkillValidationError,
        match="property is forbidden: user_id",
    ):
        validate_skill(payload)
