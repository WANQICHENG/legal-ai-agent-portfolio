"""Structured output models for legal risk review reports."""

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.evidence import ContractEvidence


RiskLevel = Literal["low", "medium", "high", "critical", "unknown"]


class LegalRiskIssue(BaseModel):
    clause: str = Field(min_length=1)
    risk: str = Field(min_length=1)
    severity: RiskLevel
    evidence: list[ContractEvidence] = Field(min_length=1)
    suggestion: str = Field(min_length=1)
    risk_category: str | None = None
    requires_legal_evidence: bool | None = None
    legal_citation_ids: list[str] = Field(default_factory=list)

    @field_validator("clause", "risk", "suggestion")
    @classmethod
    def text_fields_must_not_be_blank(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("field must not be blank")
        return normalized


Issue = LegalRiskIssue


class LegalRiskReport(BaseModel):
    summary: str = Field(min_length=1)
    risk_level: RiskLevel
    issues: list[LegalRiskIssue]
    recommendations: list[str]
    sources: list[dict[str, Any]]

    @field_validator("summary")
    @classmethod
    def summary_must_not_be_blank(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("summary must not be blank")
        return normalized

    @field_validator("recommendations")
    @classmethod
    def recommendations_must_not_be_blank(cls, values: list[str]) -> list[str]:
        normalized = [value.strip() for value in values]
        if any(not value for value in normalized):
            raise ValueError("recommendations must not contain blank values")
        return normalized
