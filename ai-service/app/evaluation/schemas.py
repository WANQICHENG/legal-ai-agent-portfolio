"""Strict schemas for versioned gold data and deterministic eval results."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.evidence import ContractEvidence
from app.schemas.legal_report import LegalRiskIssue, LegalRiskReport, RiskLevel


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EvalDocument(StrictModel):
    document_id: str
    filename: str

    @field_validator("document_id", "filename")
    @classmethod
    def non_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("document identifiers must not be blank")
        return value


class GoldEvidence(StrictModel):
    document_id: str
    filename: str | None = None
    page: int | None = Field(default=None, gt=0)
    chunk_index: int | None = Field(default=None, ge=0)
    quote: str

    @field_validator("document_id", "quote")
    @classmethod
    def required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("gold evidence text must not be blank")
        return value

    @field_validator("filename")
    @classmethod
    def optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("filename must not be blank")
        return value


class GoldMatchRules(StrictModel):
    required_dimension: str | None = None
    risk_any_keywords: list[str] = Field(default_factory=list)
    clause_any_keywords: list[str] = Field(default_factory=list)

    @field_validator("required_dimension")
    @classmethod
    def optional_dimension(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("required_dimension must not be blank")
        return value

    @field_validator("risk_any_keywords", "clause_any_keywords")
    @classmethod
    def non_blank_keywords(cls, values: list[str]) -> list[str]:
        normalized = [value.strip() for value in values]
        if any(not value for value in normalized):
            raise ValueError("match keywords must not be blank")
        return normalized

    @model_validator(mode="after")
    def requires_keyword_rule(self) -> GoldMatchRules:
        if not self.risk_any_keywords and not self.clause_any_keywords:
            raise ValueError("at least one deterministic keyword rule is required")
        return self


class GoldRisk(StrictModel):
    risk_id: str
    dimension: str
    title: str
    description: str
    severity: RiskLevel
    expected_evidence: list[GoldEvidence] = Field(min_length=1)
    match_rules: GoldMatchRules

    @field_validator("risk_id", "dimension", "title", "description")
    @classmethod
    def non_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("gold risk fields must not be blank")
        return value


class EvalCase(StrictModel):
    case_id: str
    name: str
    document: EvalDocument
    user_id: int = Field(gt=0)
    question: str
    skill: str
    expected_risks: list[GoldRisk]
    forbidden_claims: list[str] = Field(default_factory=list)

    @field_validator("case_id", "name", "question", "skill")
    @classmethod
    def non_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("eval case fields must not be blank")
        return value

    @field_validator("forbidden_claims")
    @classmethod
    def non_blank_forbidden_claims(cls, values: list[str]) -> list[str]:
        normalized = [value.strip() for value in values]
        if any(not value for value in normalized):
            raise ValueError("forbidden claims must not be blank")
        return normalized

    @model_validator(mode="after")
    def unique_risk_ids(self) -> EvalCase:
        risk_ids = [risk.risk_id for risk in self.expected_risks]
        if len(risk_ids) != len(set(risk_ids)):
            raise ValueError(f"duplicate risk_id in case {self.case_id}")
        return self


class EvidenceMatchKind(StrEnum):
    EXACT = "exact"
    NORMALIZED = "normalized"


class EvidenceMatchDetail(StrictModel):
    actual_evidence_index: int = Field(ge=0)
    gold_evidence_index: int = Field(ge=0)
    kind: EvidenceMatchKind
    evidence: ContractEvidence


class RiskMatchDetail(StrictModel):
    gold_risk_id: str
    actual_issue_index: int = Field(ge=0)
    matched_evidence: EvidenceMatchDetail
    match_reason: str
    score: int = Field(ge=0)


class CitationIntegrityFailure(StrictModel):
    actual_issue_index: int = Field(ge=0)
    actual_evidence_index: int = Field(ge=0)
    reasons: list[
        Literal[
            "wrong_document",
            "blank_filename",
            "blank_quote",
            "invalid_page",
            "invalid_chunk_index",
        ]
    ] = Field(min_length=1)


class EvalCaseResult(StrictModel):
    case_id: str
    actual_report: LegalRiskReport
    gold_risk_count: int = Field(ge=0)
    actual_risk_count: int = Field(ge=0)
    matched_risk_count: int = Field(ge=0)
    risk_recall: float | None
    actual_issue_with_citation_count: int = Field(ge=0)
    gold_aligned_issue_count: int = Field(ge=0)
    gold_citation_accuracy: float | None
    citation_count: int = Field(ge=0)
    gold_aligned_citation_count: int = Field(ge=0)
    gold_citation_precision: float | None
    citation_integrity_valid_count: int = Field(ge=0)
    citation_integrity_precision: float | None
    citation_integrity_failures: list[CitationIntegrityFailure]
    unsupported_issue_count: int = Field(ge=0)
    unsupported_claim_rate: float | None
    known_hallucination_count: int = Field(ge=0)
    latency_ms: float = Field(ge=0)
    retry_count: int | None = Field(default=None, ge=0)
    tool_call_count: int | None = Field(default=None, ge=0)
    matches: list[RiskMatchDetail]
    missed_gold_risks: list[str]
    unsupported_actual_issues: list[int]
    known_hallucination_issues: list[int]


class AggregateMetrics(StrictModel):
    case_count: int = Field(ge=0)
    gold_risk_count: int = Field(ge=0)
    actual_risk_count: int = Field(ge=0)
    matched_risk_count: int = Field(ge=0)
    risk_recall: float | None
    actual_issue_with_citation_count: int = Field(ge=0)
    gold_aligned_issue_count: int = Field(ge=0)
    gold_citation_accuracy: float | None
    citation_count: int = Field(ge=0)
    gold_aligned_citation_count: int = Field(ge=0)
    gold_citation_precision: float | None
    citation_integrity_valid_count: int = Field(ge=0)
    citation_integrity_precision: float | None
    unsupported_issue_count: int = Field(ge=0)
    unsupported_claim_rate: float | None
    known_hallucination_count: int = Field(ge=0)


class MacroMetrics(StrictModel):
    risk_recall: float | None
    gold_citation_accuracy: float | None
    gold_citation_precision: float | None
    citation_integrity_precision: float | None
    unsupported_claim_rate: float | None


class EvalRunResult(StrictModel):
    engine: Literal["agent", "legacy"]
    engine_label: str
    cases: list[EvalCaseResult]
    micro: AggregateMetrics
    macro: MacroMetrics
    total_duration_ms: float = Field(ge=0)
    average_latency_ms: float | None
    retry_rate: float | None
    average_tool_calls: float | None
    max_tool_calls: int | None
    timestamp: datetime
    code_revision: str
    metric_definitions: dict[str, str] = Field(
        default_factory=lambda: {
            "gold_citation_accuracy": (
                "Gold-aligned issues divided by actual issues with citations; "
                "affected by human Gold coverage."
            ),
            "gold_citation_precision": (
                "Gold-aligned evidence divided by all actual evidence citations; "
                "affected by human Gold coverage."
            ),
            "citation_integrity_precision": (
                "Structurally valid, nonblank, in-document-scope evidence divided "
                "by all actual evidence; independent of Gold risk coverage."
            ),
        }
    )


class EngineExecution(StrictModel):
    report: LegalRiskReport
    latency_ms: float = Field(ge=0)
    retry_count: int | None = Field(default=None, ge=0)
    tool_call_count: int | None = Field(default=None, ge=0)
