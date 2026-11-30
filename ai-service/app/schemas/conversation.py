from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.agent_skill import AgentSkillChatRequest


class FindingMemoryItemInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    finding_id: str = Field(min_length=36, max_length=36)
    risk_category: str = Field(min_length=1, max_length=100)
    severity: str = Field(min_length=1, max_length=32)
    status: Literal["VERIFIED", "CONFIRMED"]
    evidence_references: list[str] = Field(min_length=1, max_length=20)
    legal_citation_references: list[str] = Field(
        default_factory=list,
        max_length=20,
    )

    @field_validator(
        "finding_id",
        "risk_category",
        "severity",
    )
    @classmethod
    def finding_fields_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("field must not be blank")
        return value

    @field_validator("evidence_references", "legal_citation_references")
    @classmethod
    def references_must_be_bounded(cls, values: list[str]) -> list[str]:
        normalized = [value.strip() for value in values]
        if any(not value or len(value) > 512 for value in normalized):
            raise ValueError("finding references are invalid")
        if len(normalized) != len(set(normalized)):
            raise ValueError("finding references must be unique")
        return normalized


class FindingMemoryContextInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    verified_findings: list[FindingMemoryItemInput] = Field(
        default_factory=list,
        max_length=50,
    )


class ApprovalContextInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal[
        "NONE",
        "PENDING",
        "APPROVED",
        "REJECTED",
        "EXPIRED",
        "CANCELLED",
    ] = "NONE"
    approval_id: str | None = Field(default=None, min_length=36, max_length=36)
    requested_action: str | None = Field(default=None, min_length=1, max_length=64)

    @model_validator(mode="after")
    def approval_fields_match_status(self) -> "ApprovalContextInput":
        if self.status == "NONE":
            if self.approval_id is not None or self.requested_action is not None:
                raise ValueError("NONE approval cannot carry metadata")
        elif self.approval_id is None or self.requested_action is None:
            raise ValueError("approval metadata is required")
        return self


class ConversationAgentChatRequest(AgentSkillChatRequest):
    """Content-bounded request for one fresh conversation Agent run."""

    model_config = ConfigDict(extra="forbid")

    conversation_id: str = Field(min_length=36, max_length=36)
    agent_run_id: str = Field(min_length=36, max_length=36)
    skill_version: str = Field(min_length=1, max_length=32)
    finding_memory: FindingMemoryContextInput = Field(
        default_factory=FindingMemoryContextInput
    )
    approval: ApprovalContextInput = Field(default_factory=ApprovalContextInput)

    @field_validator("conversation_id", "agent_run_id", "skill_version")
    @classmethod
    def conversation_fields_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("field must not be blank")
        return value
