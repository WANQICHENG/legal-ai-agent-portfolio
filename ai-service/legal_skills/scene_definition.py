"""Versioned, scene-level Legal Skill definitions with no runtime behavior."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum


_SKILL_ID_PATTERN = re.compile(r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$")
_VERSION_PATTERN = re.compile(r"^v[1-9][0-9]*\.[0-9]+$")
_IDENTIFIER_PATTERN = re.compile(r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$")
_RISK_ID_PATTERN = re.compile(r"^[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*$")


class SkillDefinitionValidationError(ValueError):
    """Raised when scene-level Skill metadata is invalid."""


class SkillStatus(StrEnum):
    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"
    DEPRECATED = "DEPRECATED"


@dataclass(frozen=True, slots=True)
class SkillDefinition:
    """Declarative scene-level review scope; it cannot execute an Agent."""

    skill_id: str
    name: str
    version: str
    description: str
    status: SkillStatus
    contract_types: tuple[str, ...]
    review_dimensions: tuple[str, ...]
    risk_taxonomy: tuple[str, ...]
    legal_scope: tuple[str, ...]
    workflow_template: str
    output_schema: str

    def __post_init__(self) -> None:
        if _SKILL_ID_PATTERN.fullmatch(self.skill_id) is None:
            raise SkillDefinitionValidationError(
                "skill_id must use lower snake_case"
            )
        if _VERSION_PATTERN.fullmatch(self.version) is None:
            raise SkillDefinitionValidationError(
                "version must use v<major>.<minor>"
            )
        if not isinstance(self.status, SkillStatus):
            raise SkillDefinitionValidationError("status must be a SkillStatus")
        _require_text(self.name, "name")
        _require_text(self.description, "description")
        _require_values(self.contract_types, "contract_types")
        _require_identifiers(self.review_dimensions, "review_dimensions")
        _require_identifiers(self.legal_scope, "legal_scope")
        _require_values(self.risk_taxonomy, "risk_taxonomy")
        if any(
            _RISK_ID_PATTERN.fullmatch(item) is None
            for item in self.risk_taxonomy
        ):
            raise SkillDefinitionValidationError(
                "risk_taxonomy must contain upper snake_case identifiers"
            )
        for field in ("workflow_template", "output_schema"):
            if _IDENTIFIER_PATTERN.fullmatch(getattr(self, field)) is None:
                raise SkillDefinitionValidationError(
                    f"{field} must use lower snake_case"
                )

    @property
    def can_start_new_run(self) -> bool:
        """Whether policy permits this version for a future new task."""

        return self.status is SkillStatus.ACTIVE

    def to_dict(self) -> dict[str, object]:
        return {
            "skill_id": self.skill_id,
            "name": self.name,
            "version": self.version,
            "description": self.description,
            "status": self.status.value,
            "contract_types": list(self.contract_types),
            "review_dimensions": list(self.review_dimensions),
            "risk_taxonomy": list(self.risk_taxonomy),
            "legal_scope": list(self.legal_scope),
            "workflow_template": self.workflow_template,
            "output_schema": self.output_schema,
        }


def _require_text(value: str, field: str) -> None:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise SkillDefinitionValidationError(
            f"{field} must be a non-blank trimmed string"
        )


def _require_values(values: tuple[str, ...], field: str) -> None:
    if not isinstance(values, tuple) or not values:
        raise SkillDefinitionValidationError(
            f"{field} must be a non-empty tuple"
        )
    for value in values:
        _require_text(value, field)
    if len(values) != len(set(values)):
        raise SkillDefinitionValidationError(
            f"{field} must not contain duplicates"
        )


def _require_identifiers(values: tuple[str, ...], field: str) -> None:
    _require_values(values, field)
    if any(_IDENTIFIER_PATTERN.fullmatch(item) is None for item in values):
        raise SkillDefinitionValidationError(
            f"{field} must contain lower snake_case identifiers"
        )
