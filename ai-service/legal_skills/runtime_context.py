"""Frozen, safe metadata bound to one Agent execution."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from .finding_memory import FindingMemoryContext
from .professional_policy import ProfessionalSkillPolicy
from .review_mode import ReviewExecutionPolicy


class AgentExecutionContextValidationError(ValueError):
    """Raised when safe runtime Skill metadata is invalid."""


@dataclass(frozen=True, slots=True)
class AgentExecutionContext:
    """Trusted metadata only; never Prompt, reasoning, or model output."""

    request_id: str
    skill_context_id: str
    skill_id: str
    skill_version: str
    workflow_template: str
    workflow_version: str | None
    created_at: datetime
    professional_policy: ProfessionalSkillPolicy | None = None
    review_execution_policy: ReviewExecutionPolicy | None = None
    finding_memory_context: FindingMemoryContext | None = None

    def __post_init__(self) -> None:
        for field in (
            "request_id",
            "skill_context_id",
            "skill_id",
            "skill_version",
            "workflow_template",
        ):
            value = getattr(self, field)
            if not isinstance(value, str) or not value.strip():
                raise AgentExecutionContextValidationError(
                    f"{field} must be a non-blank string"
                )
        if self.workflow_version is not None and (
            not isinstance(self.workflow_version, str)
            or not self.workflow_version.strip()
        ):
            raise AgentExecutionContextValidationError(
                "workflow_version must be null or a non-blank string"
            )
        if self.professional_policy is not None:
            if not isinstance(self.professional_policy, ProfessionalSkillPolicy):
                raise AgentExecutionContextValidationError(
                    "professional_policy is invalid"
                )
            if (
                self.professional_policy.skill_id != self.skill_id
                or self.professional_policy.skill_version != self.skill_version
            ):
                raise AgentExecutionContextValidationError(
                    "professional_policy does not match Skill identity"
                )
        if self.review_execution_policy is not None:
            if not isinstance(self.review_execution_policy, ReviewExecutionPolicy):
                raise AgentExecutionContextValidationError(
                    "review_execution_policy is invalid"
                )
            if self.professional_policy is None:
                raise AgentExecutionContextValidationError(
                    "review_execution_policy requires professional_policy"
                )
            if (
                self.review_execution_policy.skill_id != self.skill_id
                or self.review_execution_policy.skill_version != self.skill_version
                or self.review_execution_policy.legal_scope
                != self.professional_policy.legal_retrieval_scope
                or not set(self.review_execution_policy.effective_review_dimensions)
                .issubset(self.professional_policy.review_dimensions)
                or not set(self.review_execution_policy.effective_risk_taxonomy)
                .issubset(self.professional_policy.risk_taxonomy)
            ):
                raise AgentExecutionContextValidationError(
                    "review_execution_policy exceeds Skill policy"
                )
        if self.finding_memory_context is not None and not isinstance(
            self.finding_memory_context,
            FindingMemoryContext,
        ):
            raise AgentExecutionContextValidationError(
                "finding_memory_context is invalid"
            )
        if (
            not isinstance(self.created_at, datetime)
            or self.created_at.tzinfo is None
            or self.created_at.utcoffset() is None
        ):
            raise AgentExecutionContextValidationError(
                "created_at must be timezone-aware"
            )

    def to_dict(self) -> dict[str, object]:
        return {
            "request_id": self.request_id,
            "skill_context_id": self.skill_context_id,
            "skill_id": self.skill_id,
            "skill_version": self.skill_version,
            "workflow_template": self.workflow_template,
            "workflow_version": self.workflow_version,
            "created_at": self.created_at.isoformat(),
            "professional_policy": (
                self.professional_policy.to_dict()
                if self.professional_policy is not None
                else None
            ),
            "review_execution_policy": (
                self.review_execution_policy.to_dict()
                if self.review_execution_policy is not None
                else None
            ),
            "finding_memory_context": (
                self.finding_memory_context.to_dict()
                if self.finding_memory_context is not None
                else None
            ),
        }
