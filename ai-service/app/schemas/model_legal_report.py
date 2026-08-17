"""Typed intermediate output accepted from the contract-review language model."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.legal_report import RiskLevel


class ModelRiskIssue(BaseModel):
    """A model risk finding that may only refer to system evidence IDs."""

    model_config = ConfigDict(extra="ignore")

    clause: str = Field(min_length=1)
    risk: str = Field(min_length=1)
    severity: RiskLevel
    evidence_ids: list[str]
    suggestion: str = Field(min_length=1)

    @field_validator("clause", "risk", "suggestion")
    @classmethod
    def text_fields_must_not_be_blank(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("field must not be blank")
        return normalized

    @field_validator("evidence_ids")
    @classmethod
    def evidence_ids_must_not_be_blank(cls, values: list[str]) -> list[str]:
        normalized = [value.strip() for value in values]
        if any(not value for value in normalized):
            raise ValueError("evidence_ids must not contain blank values")
        return normalized


class ModelLegalRiskReport(BaseModel):
    """LLM-owned analysis fields before trusted evidence is bound."""

    model_config = ConfigDict(extra="ignore")

    summary: str = Field(min_length=1)
    risk_level: RiskLevel
    issues: list[ModelRiskIssue]
    recommendations: list[str]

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
