"""Frozen, content-free Skill metadata bound to one Agent execution."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


class AgentExecutionContextValidationError(ValueError):
    """Raised when safe runtime Skill metadata is invalid."""


@dataclass(frozen=True, slots=True)
class AgentExecutionContext:
    """Runtime metadata only; it contains no Agent input or legal content."""

    request_id: str
    skill_context_id: str
    skill_id: str
    skill_version: str
    workflow_template: str
    workflow_version: str | None
    created_at: datetime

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
        if (
            not isinstance(self.created_at, datetime)
            or self.created_at.tzinfo is None
            or self.created_at.utcoffset() is None
        ):
            raise AgentExecutionContextValidationError(
                "created_at must be timezone-aware"
            )

    def to_dict(self) -> dict[str, str | None]:
        return {
            "request_id": self.request_id,
            "skill_context_id": self.skill_context_id,
            "skill_id": self.skill_id,
            "skill_version": self.skill_version,
            "workflow_template": self.workflow_template,
            "workflow_version": self.workflow_version,
            "created_at": self.created_at.isoformat(),
        }
