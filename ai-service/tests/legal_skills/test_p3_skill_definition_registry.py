from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from legal_skills.scene_definition import (
    SkillDefinition,
    SkillDefinitionValidationError,
    SkillStatus,
)
from legal_skills.scene_loader import (
    SCENE_SKILLS_ROOT,
    SkillDefinitionLoadError,
    load_skill_definition,
    load_skill_definitions,
)
from legal_skills.scene_registry import (
    DuplicateSkillDefinitionError,
    SkillRegistry,
    SkillVersionUnavailableError,
)


def _active_skill() -> SkillDefinition:
    return SkillDefinition(
        skill_id="saas_contract_review",
        name="SaaS Contract Review",
        version="v1.0",
        description="Scene-level SaaS review metadata.",
        status=SkillStatus.ACTIVE,
        contract_types=("SaaS Agreement",),
        review_dimensions=("payment", "liability"),
        risk_taxonomy=("PAYMENT_RISK", "LIABILITY_RISK"),
        legal_scope=("contract_law",),
        workflow_template="contract_review_v1",
        output_schema="risk_report_v1",
    )


def test_scene_skill_schema_declares_required_fields_and_lifecycle() -> None:
    schema_path = (
        SCENE_SKILLS_ROOT.parent.parent
        / "schemas"
        / "scene_skill_definition.schema.json"
    )
    schema = json.loads(schema_path.read_text(encoding="utf-8"))

    assert set(schema["required"]) == set(_active_skill().to_dict())
    assert schema["additionalProperties"] is False
    assert schema["properties"]["status"]["enum"] == [
        "DRAFT",
        "ACTIVE",
        "DEPRECATED",
    ]


def test_model_validates_required_metadata_and_version() -> None:
    skill = _active_skill()

    assert skill.can_start_new_run is True
    assert skill.version == "v1.0"

    with pytest.raises(
        SkillDefinitionValidationError,
        match="version must use",
    ):
        replace(skill, version="1.0")
    with pytest.raises(
        SkillDefinitionValidationError,
        match="risk_taxonomy",
    ):
        replace(skill, risk_taxonomy=("payment",))


def test_loader_rejects_missing_required_field(tmp_path: Path) -> None:
    payload = _active_skill().to_dict()
    payload.pop("legal_scope")
    path = tmp_path / "missing.json"
    path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(
        SkillDefinitionLoadError,
        match="missing fields: legal_scope",
    ):
        load_skill_definition(path)


def test_three_initial_scene_skills_load_deterministically() -> None:
    skills = load_skill_definitions()

    assert [skill.skill_id for skill in skills] == [
        "nda_review",
        "saas_contract_review",
        "service_agreement_review",
    ]
    assert all(skill.version == "v1.0" for skill in skills)
    assert all(skill.status is SkillStatus.ACTIVE for skill in skills)


@pytest.mark.parametrize(
    ("skill_id", "expected_dimensions", "expected_taxonomy"),
    [
        (
            "saas_contract_review",
            {"payment", "sla", "liability", "termination", "data_protection"},
            {"PAYMENT_RISK", "SLA_RISK", "LIABILITY_RISK"},
        ),
        (
            "nda_review",
            {
                "confidentiality_obligation",
                "permitted_disclosure",
                "intellectual_property",
                "duration",
            },
            {
                "CONFIDENTIALITY_OBLIGATION_RISK",
                "PERMITTED_DISCLOSURE_RISK",
                "INTELLECTUAL_PROPERTY_RISK",
            },
        ),
        (
            "service_agreement_review",
            {"scope", "payment", "breach", "termination"},
            {"SCOPE_RISK", "PAYMENT_RISK", "BREACH_RISK"},
        ),
    ],
)
def test_initial_skill_scope_and_taxonomy(
    skill_id: str,
    expected_dimensions: set[str],
    expected_taxonomy: set[str],
) -> None:
    skills = {item.skill_id: item for item in load_skill_definitions()}
    skill = skills[skill_id]

    assert set(skill.review_dimensions).issuperset(expected_dimensions)
    assert set(skill.risk_taxonomy).issuperset(expected_taxonomy)
    assert skill.workflow_template == "contract_review_v1"
    assert skill.output_schema == "risk_report_v1"


def test_registry_register_get_list_and_exists() -> None:
    registry = SkillRegistry()
    skills = load_skill_definitions()
    for skill in reversed(skills):
        registry.register(skill)

    assert registry.get("saas_contract_review", "v1.0") is not None
    assert registry.get("saas_contract_review", "v9.0") is None
    assert registry.exists("nda_review")
    assert registry.exists("nda_review", "v1.0")
    assert [item.skill_id for item in registry.list()] == [
        "nda_review",
        "saas_contract_review",
        "service_agreement_review",
    ]


def test_registry_rejects_duplicate_id_and_version() -> None:
    registry = SkillRegistry()
    skill = _active_skill()
    registry.register(skill)

    with pytest.raises(
        DuplicateSkillDefinitionError,
        match="saas_contract_review@v1.0",
    ):
        registry.register(skill)

    assert registry.list() == (skill,)


def test_registry_retains_versions_and_blocks_deprecated_new_runs() -> None:
    registry = SkillRegistry()
    active = _active_skill()
    deprecated = replace(
        active,
        version="v2.0",
        status=SkillStatus.DEPRECATED,
    )
    registry.register(active)
    registry.register(deprecated)

    assert registry.get_for_new_run(active.skill_id, active.version) is active
    assert registry.get(active.skill_id, deprecated.version) is deprecated
    with pytest.raises(SkillVersionUnavailableError, match="not ACTIVE"):
        registry.get_for_new_run(deprecated.skill_id, deprecated.version)


def test_skill_metadata_excludes_sensitive_runtime_fields() -> None:
    serialized = json.dumps(_active_skill().to_dict()).lower()

    for forbidden in (
        "contract_content",
        "user_data",
        "prompt_text",
        "api_key",
        "jwt",
        "model_output",
    ):
        assert forbidden not in serialized
