"""Strict schemas at the trusted-runtime and LLM-output boundaries."""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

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


class AgentProfessionalPolicy(BaseModel):
    """Minimal trusted professional configuration consumed by Agent nodes."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    skill_id: str
    skill_version: str
    policy_version: str
    review_dimensions: tuple[str, ...]
    risk_taxonomy: tuple[str, ...]
    contract_retrieval_scope: tuple[str, ...]
    legal_retrieval_scope: tuple[str, ...]
    required_review_topics: tuple[str, ...]
    recommendation_policy: tuple[str, ...]
    legal_basis_insufficient_allowed: bool = True

    @field_validator(
        "skill_id",
        "skill_version",
        "policy_version",
    )
    @classmethod
    def professional_identifiers_must_not_be_blank(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("professional policy identifiers must not be blank")
        return normalized

    @field_validator(
        "review_dimensions",
        "risk_taxonomy",
        "contract_retrieval_scope",
        "legal_retrieval_scope",
        "required_review_topics",
        "recommendation_policy",
    )
    @classmethod
    def professional_scopes_must_be_unique(
        cls,
        values: tuple[str, ...],
    ) -> tuple[str, ...]:
        if not values or any(not value.strip() for value in values):
            raise ValueError("professional policy scopes must be non-empty")
        if len(values) != len(set(values)):
            raise ValueError("professional policy scopes must be unique")
        return values


class AgentReviewExecutionPolicy(BaseModel):
    """Minimal trusted Skill + Review Mode composition consumed by Agent nodes."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    skill_id: str
    skill_version: str
    review_mode: Literal[
        "comprehensive", "party_a", "party_b", "clause_focused", "custom"
    ]
    review_mode_version: str
    perspective: Literal["neutral", "party_a", "party_b"]
    effective_review_dimensions: tuple[str, ...]
    effective_risk_taxonomy: tuple[str, ...]
    contract_retrieval_scope: tuple[str, ...]
    legal_scope: tuple[str, ...]
    recommendation_focus: tuple[str, ...]
    authorized_recommendation_policy: tuple[str, ...]
    custom_topics: tuple[str, ...] = ()

    @field_validator("skill_id", "skill_version", "review_mode_version")
    @classmethod
    def review_identifiers_must_not_be_blank(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("review policy identifiers must not be blank")
        return normalized

    @field_validator(
        "effective_review_dimensions",
        "effective_risk_taxonomy",
        "contract_retrieval_scope",
        "legal_scope",
        "recommendation_focus",
        "authorized_recommendation_policy",
        "custom_topics",
    )
    @classmethod
    def review_policy_values_must_be_unique(
        cls,
        values: tuple[str, ...],
    ) -> tuple[str, ...]:
        if any(not value.strip() for value in values):
            raise ValueError("review policy values must not be blank")
        if len(values) != len(set(values)):
            raise ValueError("review policy values must be unique")
        return values

    @model_validator(mode="after")
    def required_review_policy_values(self) -> "AgentReviewExecutionPolicy":
        if not self.legal_scope:
            raise ValueError("review legal scope must not be empty")
        if not self.recommendation_focus:
            raise ValueError("review recommendation focus must not be empty")
        if not self.authorized_recommendation_policy:
            raise ValueError("authorized recommendation policy must not be empty")
        return self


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
    professional_policy: AgentProfessionalPolicy | None = None
    review_execution_policy: AgentReviewExecutionPolicy | None = None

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


class LegalEvidence(BaseModel):
    """Trusted public-law evidence returned only by the legal_laws retriever."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    article_id: str
    document_id: str | None = None
    document_version: str | None = None
    law_name: str
    article_number: str
    content: str
    category: str
    status: Literal["active", "repealed", "unknown"]
    effective_date: str
    source: str
    source_url: str | None = None
    content_hash: str | None = None
    score: float

    @field_validator(
        "article_id",
        "law_name",
        "article_number",
        "content",
        "category",
        "effective_date",
        "source",
    )
    @classmethod
    def legal_evidence_text_must_not_be_blank(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("legal evidence fields must not be blank")
        return normalized

    @field_validator(
        "document_id",
        "document_version",
        "source_url",
        "content_hash",
    )
    @classmethod
    def optional_provenance_must_not_be_blank(
        cls,
        value: str | None,
    ) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("legal evidence provenance must not be blank")
        return normalized

    @field_validator("document_version")
    @classmethod
    def evidence_version_must_be_valid(cls, value: str | None) -> str | None:
        if value is not None and re.fullmatch(
            r"[0-9]+\.[0-9]+(?:\.[0-9]+)?(?:[-+][0-9A-Za-z.-]+)?",
            value,
        ) is None:
            raise ValueError("legal evidence version is invalid")
        return value

    @field_validator("source_url")
    @classmethod
    def evidence_source_url_must_be_valid(cls, value: str | None) -> str | None:
        if value is not None and not value.startswith(("http://", "https://")):
            raise ValueError("legal evidence source_url is invalid")
        return value

    @field_validator("content_hash")
    @classmethod
    def evidence_hash_must_be_valid(cls, value: str | None) -> str | None:
        if value is not None and re.fullmatch(r"[0-9a-f]{64}", value) is None:
            raise ValueError("legal evidence content_hash is invalid")
        return value


class LegalEvidenceEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    evidence_id: str = Field(pattern=r"^L[1-9][0-9]*$")
    evidence: LegalEvidence


class LegalCitation(BaseModel):
    """Internal citation copied exactly from retriever-owned legal evidence."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    type: Literal["legal"] = "legal"
    citation_id: str = Field(pattern=r"^LC[1-9][0-9]*$")
    evidence_id: str = Field(pattern=r"^L[1-9][0-9]*$")
    article_id: str
    law_name: str
    article_number: str
    status: Literal["active", "repealed", "unknown"]
    effective_date: str
    source: str
    version: str | None = None
    source_url: str | None = None
    content_hash: str | None = None

    @field_validator(
        "article_id",
        "law_name",
        "article_number",
        "effective_date",
        "source",
    )
    @classmethod
    def citation_text_must_not_be_blank(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("legal citation fields must not be blank")
        return normalized

    @field_validator("version", "source_url", "content_hash")
    @classmethod
    def citation_provenance_must_not_be_blank(
        cls,
        value: str | None,
    ) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("legal citation provenance must not be blank")
        return normalized

    @field_validator("version")
    @classmethod
    def citation_version_must_be_valid(cls, value: str | None) -> str | None:
        if value is not None and re.fullmatch(
            r"[0-9]+\.[0-9]+(?:\.[0-9]+)?(?:[-+][0-9A-Za-z.-]+)?",
            value,
        ) is None:
            raise ValueError("legal citation version is invalid")
        return value

    @field_validator("source_url")
    @classmethod
    def citation_source_url_must_be_valid(cls, value: str | None) -> str | None:
        if value is not None and not value.startswith(("http://", "https://")):
            raise ValueError("legal citation source_url is invalid")
        return value

    @field_validator("content_hash")
    @classmethod
    def citation_hash_must_be_valid(cls, value: str | None) -> str | None:
        if value is not None and re.fullmatch(r"[0-9a-f]{64}", value) is None:
            raise ValueError("legal citation content_hash is invalid")
        return value


class RiskEvidenceBinding(BaseModel):
    """Evidence IDs bound to one verified risk item."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    contract_citations: list[str] = Field(default_factory=list)
    legal_citations: list[str] = Field(default_factory=list)

    @field_validator("contract_citations")
    @classmethod
    def contract_ids_must_be_valid(cls, values: list[str]) -> list[str]:
        if any(re.fullmatch(r"E[1-9][0-9]*", value) is None for value in values):
            raise ValueError("contract citation IDs must be E identifiers")
        return values

    @field_validator("legal_citations")
    @classmethod
    def legal_ids_must_be_valid(cls, values: list[str]) -> list[str]:
        if any(re.fullmatch(r"L[1-9][0-9]*", value) is None for value in values):
            raise ValueError("legal citation IDs must be L identifiers")
        return values


class ContractEvidenceContext(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    type: Literal["contract"] = "contract"
    evidence_id: str
    page: int | None
    quote: str


class LegalEvidenceContext(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    type: Literal["legal"] = "legal"
    evidence_id: str
    law_name: str
    article_number: str
    content: str
    status: Literal["active", "repealed", "unknown"]


UnifiedEvidence = ContractEvidenceContext | LegalEvidenceContext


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


MAX_REASONER_ISSUES = 8
MAX_REASONER_CLAUSE_CHARS = 80
MAX_REASONER_SUMMARY_CHARS = 240
MAX_REASONER_SUGGESTION_CHARS = 160
MAX_REASONER_EVIDENCE_IDS = 8
MAX_REASONER_LEGAL_EVIDENCE_IDS = 4
ReasonerEvidenceId = Annotated[str, Field(min_length=1, max_length=12)]


class ModelCandidateRiskIssue(BaseModel):
    """LLM-owned risk fields that can only refer to system evidence IDs."""

    model_config = ConfigDict(extra="forbid")

    clause: str = Field(max_length=MAX_REASONER_CLAUSE_CHARS)
    risk: str = Field(
        max_length=MAX_REASONER_SUMMARY_CHARS,
        description="Concise reasoning summary; do not repeat evidence text.",
    )
    severity: RiskLevel
    evidence_ids: list[ReasonerEvidenceId] = Field(
        max_length=MAX_REASONER_EVIDENCE_IDS
    )
    legal_evidence_ids: list[ReasonerEvidenceId] = Field(
        default_factory=list,
        max_length=MAX_REASONER_LEGAL_EVIDENCE_IDS,
    )
    requires_legal_evidence: bool = False
    suggestion: str = Field(max_length=MAX_REASONER_SUGGESTION_CHARS)
    risk_category: str = Field(max_length=64)
    recommendation_focus: str = Field(
        default="evidence_remediation",
        max_length=64,
    )

    @field_validator("clause", "risk", "suggestion", "risk_category", "recommendation_focus")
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

    @field_validator("legal_evidence_ids")
    @classmethod
    def legal_evidence_ids_must_not_be_blank(cls, values: list[str]) -> list[str]:
        normalized = [value.strip() for value in values]
        if any(not value for value in normalized):
            raise ValueError("legal evidence IDs must not be blank")
        return normalized


class ModelCandidateAnalysis(BaseModel):
    model_config = ConfigDict(extra="forbid")

    issues: list[ModelCandidateRiskIssue] = Field(max_length=MAX_REASONER_ISSUES)


class CandidateRiskIssue(BaseModel):
    """Runtime candidate with a system-assigned, non-LLM ID."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    candidate_id: str = Field(pattern=r"^R[1-9][0-9]*$")
    clause: str
    risk: str
    severity: RiskLevel
    evidence_ids: list[str]
    legal_evidence_ids: list[str] = Field(default_factory=list)
    requires_legal_evidence: bool = False
    suggestion: str
    risk_category: str = "OTHER_RELEVANT_RISK"
    recommendation_focus: str = "evidence_remediation"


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
    supported_legal_evidence_ids: list[str] = Field(default_factory=list)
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
    evidence: list[ContractEvidence] = Field(default_factory=list)
    legal_evidence: list[LegalEvidence] = Field(default_factory=list)
    legal_citations: list[LegalCitation] = Field(default_factory=list)
    evidence_binding: RiskEvidenceBinding = Field(
        default_factory=RiskEvidenceBinding
    )
    suggestion: str
    risk_category: str | None = None
    requires_legal_evidence: bool = False

    @model_validator(mode="after")
    def evidence_binding_must_match_verified_evidence(self) -> VerifiedRiskIssue:
        if not (
            self.evidence_binding.contract_citations
            or self.evidence_binding.legal_citations
        ):
            raise ValueError(
                "verified risk requires contract evidence binding or legal evidence binding"
            )
        if self.evidence_binding.contract_citations != self.evidence_ids:
            raise ValueError("contract evidence binding must match evidence IDs")
        if len(self.evidence) != len(self.evidence_ids):
            raise ValueError("contract evidence and IDs must have equal length")
        if [item.evidence_id for item in self.legal_citations] != (
            self.evidence_binding.legal_citations
        ):
            raise ValueError("legal citation binding must match legal citations")
        if len(self.legal_evidence) != len(self.legal_citations):
            raise ValueError("legal evidence and citations must have equal length")
        if self.requires_legal_evidence and not self.legal_citations:
            raise ValueError("verified legal claim requires a legal citation")
        return self


class VerifiedAgentResult(BaseModel):
    """Phase 1B internal result; adaptation to LegalRiskReport is Phase 1C."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    summary: str
    issues: list[VerifiedRiskIssue]
