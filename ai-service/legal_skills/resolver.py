"""Trusted manual resolver for versioned scene-level Skill metadata."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone
from enum import StrEnum

from .professional_policy import (
    DEFAULT_PROFESSIONAL_POLICY_REGISTRY,
    ProfessionalSkillPolicy,
    ProfessionalSkillPolicyError,
    ProfessionalSkillPolicyRegistry,
)
from .scene_definition import SkillDefinition, SkillStatus
from .scene_registry import SkillRegistry
from .workflow_context import (
    SkillWorkflowContext,
    SkillWorkflowContextValidationError,
)


class SkillResolutionCode(StrEnum):
    SKILL_NOT_FOUND = "SKILL_NOT_FOUND"
    SKILL_VERSION_NOT_FOUND = "SKILL_VERSION_NOT_FOUND"
    SKILL_NOT_ACTIVE = "SKILL_NOT_ACTIVE"
    INVALID_SKILL_DEFINITION = "INVALID_SKILL_DEFINITION"


class SkillResolutionError(LookupError):
    """Stable fail-closed resolution error without request or contract data."""

    def __init__(self, code: SkillResolutionCode) -> None:
        self.code = code
        super().__init__(code.value)


class SkillResolver:
    """Resolve an explicitly selected ID/version; never classify content."""

    def __init__(
        self,
        registry: SkillRegistry,
        *,
        now_factory: Callable[[], datetime] | None = None,
        policy_registry: ProfessionalSkillPolicyRegistry | None = None,
    ) -> None:
        if not isinstance(registry, SkillRegistry):
            raise TypeError("registry must be a SkillRegistry")
        self._registry = registry
        self._policy_registry = (
            policy_registry or DEFAULT_PROFESSIONAL_POLICY_REGISTRY
        )
        self._now_factory = now_factory or (
            lambda: datetime.now(timezone.utc)
        )

    def resolve(
        self,
        skill_id: str,
        skill_version: str,
    ) -> SkillWorkflowContext:
        normalized_id = _normalized_selection(skill_id)
        if normalized_id is None or not self._registry.exists(normalized_id):
            raise SkillResolutionError(SkillResolutionCode.SKILL_NOT_FOUND)

        normalized_version = _normalized_selection(skill_version)
        if normalized_version is None:
            raise SkillResolutionError(
                SkillResolutionCode.SKILL_VERSION_NOT_FOUND
            )
        definition = self._registry.get(normalized_id, normalized_version)
        if definition is None:
            raise SkillResolutionError(
                SkillResolutionCode.SKILL_VERSION_NOT_FOUND
            )
        if definition.status is not SkillStatus.ACTIVE:
            raise SkillResolutionError(SkillResolutionCode.SKILL_NOT_ACTIVE)
        try:
            policy = self._policy_registry.get(
                definition.skill_id,
                definition.version,
            )
        except ProfessionalSkillPolicyError as exc:
            raise SkillResolutionError(
                SkillResolutionCode.INVALID_SKILL_DEFINITION
            ) from exc
        return _create_context(definition, policy, self._now_factory)


def resolve_skill(
    registry: SkillRegistry,
    skill_id: str,
    skill_version: str,
    *,
    now_factory: Callable[[], datetime] | None = None,
    policy_registry: ProfessionalSkillPolicyRegistry | None = None,
) -> SkillWorkflowContext:
    """Convenience entry point for an explicitly supplied Skill selection."""

    return SkillResolver(
        registry,
        now_factory=now_factory,
        policy_registry=policy_registry,
    ).resolve(skill_id, skill_version)


def _create_context(
    definition: SkillDefinition,
    policy: ProfessionalSkillPolicy,
    now_factory: Callable[[], datetime],
) -> SkillWorkflowContext:
    try:
        _validate_definition(definition)
        return SkillWorkflowContext(
            skill_id=definition.skill_id,
            skill_version=definition.version,
            skill_name=definition.name,
            contract_types=tuple(definition.contract_types),
            review_dimensions=tuple(definition.review_dimensions),
            risk_taxonomy=tuple(definition.risk_taxonomy),
            legal_scope=tuple(definition.legal_scope),
            workflow_template=definition.workflow_template,
            output_schema=definition.output_schema,
            professional_policy=policy,
            created_at=now_factory(),
        )
    except (
        AttributeError,
        TypeError,
        ValueError,
        SkillWorkflowContextValidationError,
    ) as exc:
        raise SkillResolutionError(
            SkillResolutionCode.INVALID_SKILL_DEFINITION
        ) from exc


def _validate_definition(definition: SkillDefinition) -> None:
    if not isinstance(definition, SkillDefinition):
        raise TypeError("resolved value must be a SkillDefinition")
    values = (
        definition.contract_types,
        definition.review_dimensions,
        definition.risk_taxonomy,
        definition.legal_scope,
    )
    if any(not isinstance(value, tuple) or not value for value in values):
        raise ValueError("resolved Skill definition is incomplete")


def _normalized_selection(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = value.strip()
    return normalized or None
