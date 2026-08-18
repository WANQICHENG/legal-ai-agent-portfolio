"""Strict schemas at the trusted-runtime and LLM-output boundaries."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.evidence import ContractEvidence
from app.schemas.legal_report import RiskLevel


class AgentRunMode(StrEnum):
    BATCH_REVIEW = "batch_review"
    INTERACTIVE = "interactive"


class ReviewDimension(StrEnum):
    SERVICE_SCOPE = "service_scope"
    PAYMENT = "payment"
    TERM = "term"
    RENEWAL = "renewal"
    TERMINATION = "termination"
    LIABILITY = "liability"
    OTHER = "other"


class AgentRuntimeContext(BaseModel):
    """Immutable values injected by the trusted application boundary."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    run_id: str
    user_id: int = Field(gt=0)
    document_id: str
    skill: str
    mode: AgentRunMode = AgentRunMode.BATCH_REVIEW
    max_retries: int = Field(default=1, ge=0)
    max_tool_calls: int = Field(default=8, ge=1)
    max_evidence: int = Field(default=20, ge=1)

    @field_validator("run_id", "document_id", "skill")
    @classmethod
    def non_blank_runtime_string(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("runtime identifiers must not be blank")
        return normalized


class EvidenceSearchStep(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool: Literal["contract_evidence_search"]
    purpose: str
    query: str
    top_k: int = Field(ge=1, le=5)

    @field_validator("purpose", "query")
    @classmethod
    def non_blank_search_string(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("step text must not be blank")
        return normalized


class MetadataStep(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool: Literal["contract_metadata"]
    purpose: str

    @field_validator("purpose")
    @classmethod
    def non_blank_purpose(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("purpose must not be blank")
        return normalized


PlannerStep = Annotated[
    EvidenceSearchStep | MetadataStep,
    Field(discriminator="tool"),
]


class AgentPlan(BaseModel):
    """Planner output. It contains execution intent, never legal conclusions."""

    model_config = ConfigDict(extra="forbid")

    intent: Literal["contract_review"]
    party_role: str | None
    jurisdiction: str
    review_scope: list[ReviewDimension]
    assumptions: list[str]
    missing_context: list[str]
    steps: list[PlannerStep]


class EvidenceEntry(BaseModel):
    """A system-assigned ID paired with existing trusted contract evidence."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    evidence_id: str = Field(pattern=r"^E[1-9][0-9]*$")
    evidence: ContractEvidence


def evidence_id_for(sequence: int) -> str:
    """Create an evidence ID; allocation and deduplication belong to Phase 1B."""

    if sequence < 1:
        raise ValueError("evidence sequence must be positive")
    return f"E{sequence}"


class AgentSkillProfile(BaseModel):
    """Immutable capability policy for one Agent Core skill."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    allowed_tools: frozenset[str]
    allowed_intents: frozenset[str]
    review_dimensions: tuple[ReviewDimension, ...]
    planner_instructions: str
    reasoner_instructions: str
    verifier_policy: str


class ToolExecutionResult(BaseModel):
    """Small serializable envelope returned by Agent Core tools."""

    model_config = ConfigDict(extra="forbid")

    tool_name: str
    success: bool
    data: dict[str, Any]
    result_count: int = Field(ge=0)


class ModelCandidateRiskIssue(BaseModel):
    """LLM-owned risk fields that can only refer to system evidence IDs."""

    model_config = ConfigDict(extra="forbid")

    clause: str
    risk: str
    severity: RiskLevel
    evidence_ids: list[str]
    suggestion: str

    @field_validator("clause", "risk", "suggestion")
    @classmethod
    def candidate_text_must_not_be_blank(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("candidate text must not be blank")
        return normalized

    @field_validator("evidence_ids")
    @classmethod
    def candidate_evidence_ids_must_not_be_blank(cls, values: list[str]) -> list[str]:
        normalized = [value.strip() for value in values]
        if any(not value for value in normalized):
            raise ValueError("candidate evidence IDs must not be blank")
        return normalized


class ModelCandidateAnalysis(BaseModel):
    model_config = ConfigDict(extra="forbid")

    issues: list[ModelCandidateRiskIssue]


class CandidateRiskIssue(BaseModel):
    """Runtime candidate with a system-assigned, non-LLM ID."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    candidate_id: str = Field(pattern=r"^R[1-9][0-9]*$")
    clause: str
    risk: str
    severity: RiskLevel
    evidence_ids: list[str]
    suggestion: str


class VerificationStatus(StrEnum):
    SUPPORTED = "supported"
    NEEDS_MORE_EVIDENCE = "needs_more_evidence"
    UNSUPPORTED = "unsupported"


class IssueVerification(BaseModel):
    """Small semantic-verifier decision; never a reasoning transcript."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    candidate_id: str = Field(pattern=r"^R[1-9][0-9]*$")
    status: VerificationStatus
    supported_evidence_ids: list[str]
    reason_code: str
    retry_queries: list[str] = Field(default_factory=list)


class VerificationResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    issues: list[IssueVerification]
    requires_more_evidence: bool
    retry_queries: list[str]
    supported_count: int = Field(ge=0)
    unsupported_count: int = Field(ge=0)
    needs_more_evidence_count: int = Field(ge=0)


class VerifiedRiskIssue(BaseModel):
    """Internal final issue bound only to trusted runtime evidence."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    candidate_id: str
    clause: str
    risk: str
    severity: RiskLevel
    evidence_ids: list[str]
    evidence: list[ContractEvidence] = Field(min_length=1)
    suggestion: str


class VerifiedAgentResult(BaseModel):
    """Phase 1B internal result; adaptation to LegalRiskReport is Phase 1C."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    summary: str
    issues: list[VerifiedRiskIssue]
