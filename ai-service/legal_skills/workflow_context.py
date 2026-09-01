"""Immutable, content-free context resolved from one scene-level Skill."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from .professional_policy import ProfessionalSkillPolicy


class SkillWorkflowContextValidationError(ValueError):
    """Raised when a resolved workflow context is structurally invalid."""


@dataclass(frozen=True, slots=True)
class SkillWorkflowContext:
    """A frozen policy snapshot; it contains no executable workflow."""

    skill_id: str
    skill_version: str
    skill_name: str
    contract_types: tuple[str, ...]
    review_dimensions: tuple[str, ...]
    risk_taxonomy: tuple[str, ...]
    legal_scope: tuple[str, ...]
    workflow_template: str
    output_schema: str
    professional_policy: ProfessionalSkillPolicy
    created_at: datetime

    def __post_init__(self) -> None:
        for field in (
            "skill_id",
            "skill_version",
            "skill_name",
            "workflow_template",
            "output_schema",
        ):
            value = getattr(self, field)
            if not isinstance(value, str) or not value.strip():
                raise SkillWorkflowContextValidationError(
                    f"{field} must be a non-blank string"
                )
        for field in (
            "contract_types",
            "review_dimensions",
            "risk_taxonomy",
            "legal_scope",
        ):
            _validate_values(getattr(self, field), field)
        if not isinstance(self.professional_policy, ProfessionalSkillPolicy):
            raise SkillWorkflowContextValidationError(
                "professional_policy must be a ProfessionalSkillPolicy"
            )
        if (
            self.professional_policy.skill_id != self.skill_id
            or self.professional_policy.skill_version != self.skill_version
            or self.professional_policy.review_dimensions != self.review_dimensions
            or self.professional_policy.risk_taxonomy != self.risk_taxonomy
            or self.professional_policy.legal_retrieval_scope != self.legal_scope
        ):
            raise SkillWorkflowContextValidationError(
                "professional policy does not match resolved Skill definition"
            )
        if (
            not isinstance(self.created_at, datetime)
            or self.created_at.tzinfo is None
            or self.created_at.utcoffset() is None
        ):
            raise SkillWorkflowContextValidationError(
                "created_at must be timezone-aware"
            )

    def to_dict(self) -> dict[str, object]:
        return {
            "skill_id": self.skill_id,
            "skill_version": self.skill_version,
            "skill_name": self.skill_name,
            "contract_types": list(self.contract_types),
            "review_dimensions": list(self.review_dimensions),
            "risk_taxonomy": list(self.risk_taxonomy),
            "legal_scope": list(self.legal_scope),
            "workflow_template": self.workflow_template,
            "output_schema": self.output_schema,
            "professional_policy": self.professional_policy.to_dict(),
            "created_at": self.created_at.isoformat(),
        }


def _validate_values(values: tuple[str, ...], field: str) -> None:
    if not isinstance(values, tuple) or not values:
        raise SkillWorkflowContextValidationError(
            f"{field} must be a non-empty tuple"
        )
    if any(
        not isinstance(item, str) or not item.strip()
        for item in values
    ):
        raise SkillWorkflowContextValidationError(
            f"{field} must contain non-blank strings"
        )
    if len(values) != len(set(values)):
        raise SkillWorkflowContextValidationError(
            f"{field} must not contain duplicates"
        )
