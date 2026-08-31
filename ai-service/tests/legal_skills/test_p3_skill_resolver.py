from __future__ import annotations

import json
from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timezone

import pytest

from legal_skills.resolver import (
    SkillResolutionCode,
    SkillResolutionError,
    SkillResolver,
    resolve_skill,
)
from legal_skills.scene_definition import SkillStatus
from legal_skills.scene_loader import load_skill_definitions
from legal_skills.scene_registry import SkillRegistry
from legal_skills.workflow_context import SkillWorkflowContext


_FIXED_TIME = datetime(2026, 8, 26, 9, 30, tzinfo=timezone.utc)


def _registry() -> SkillRegistry:
    registry = SkillRegistry()
    for skill in load_skill_definitions():
        registry.register(skill)
    return registry


def _resolver(registry: SkillRegistry | None = None) -> SkillResolver:
    return SkillResolver(
        registry or _registry(),
        now_factory=lambda: _FIXED_TIME,
    )


@pytest.mark.parametrize(
    "skill_id",
    [
        "saas_contract_review",
        "nda_review",
        "service_agreement_review",
    ],
)
def test_all_initial_scene_skills_resolve(skill_id: str) -> None:
    context = _resolver().resolve(skill_id, "v1.0")

    assert isinstance(context, SkillWorkflowContext)
    assert context.skill_id == skill_id
    assert context.skill_version == "v1.0"
    assert context.created_at == _FIXED_TIME
    assert context.review_dimensions
    assert context.risk_taxonomy


def test_saas_context_is_copied_from_registered_definition() -> None:
    registry = _registry()
    definition = registry.get("saas_contract_review", "v1.0")
    assert definition is not None

    context = resolve_skill(
        registry,
        definition.skill_id,
        definition.version,
        now_factory=lambda: _FIXED_TIME,
    )

    assert context.skill_name == definition.name
    assert context.contract_types == definition.contract_types
    assert context.review_dimensions == definition.review_dimensions
    assert context.risk_taxonomy == definition.risk_taxonomy
    assert context.legal_scope == definition.legal_scope
    assert context.workflow_template == definition.workflow_template
    assert context.output_schema == definition.output_schema


def test_unknown_skill_fails_closed() -> None:
    with pytest.raises(SkillResolutionError) as captured:
        _resolver().resolve("unknown_skill", "v1.0")

    assert captured.value.code is SkillResolutionCode.SKILL_NOT_FOUND
    assert str(captured.value) == "SKILL_NOT_FOUND"


def test_unknown_version_fails_closed() -> None:
    with pytest.raises(SkillResolutionError) as captured:
        _resolver().resolve("saas_contract_review", "v99")

    assert (
        captured.value.code
        is SkillResolutionCode.SKILL_VERSION_NOT_FOUND
    )


@pytest.mark.parametrize("status", [SkillStatus.DRAFT, SkillStatus.DEPRECATED])
def test_non_active_skill_cannot_create_new_context(
    status: SkillStatus,
) -> None:
    registry = SkillRegistry()
    source = load_skill_definitions()[0]
    registry.register(replace(source, status=status))

    with pytest.raises(SkillResolutionError) as captured:
        _resolver(registry).resolve(source.skill_id, source.version)

    assert captured.value.code is SkillResolutionCode.SKILL_NOT_ACTIVE


def test_incomplete_registered_definition_fails_closed() -> None:
    registry = SkillRegistry()
    definition = load_skill_definitions()[0]
    registry.register(definition)
    object.__setattr__(definition, "risk_taxonomy", ())

    with pytest.raises(SkillResolutionError) as captured:
        _resolver(registry).resolve(definition.skill_id, definition.version)

    assert (
        captured.value.code
        is SkillResolutionCode.INVALID_SKILL_DEFINITION
    )


def test_context_is_frozen_and_contains_no_sensitive_fields() -> None:
    context = _resolver().resolve("saas_contract_review", "v1.0")

    with pytest.raises(FrozenInstanceError):
        context.skill_name = "changed"  # type: ignore[misc]

    serialized = json.dumps(context.to_dict()).lower()
    for forbidden in (
        "contract_content",
        "document_content",
        "evidence",
        "prompt",
        "llm_output",
        "api_key",
        "jwt",
        "user_secret",
    ):
        assert forbidden not in serialized
