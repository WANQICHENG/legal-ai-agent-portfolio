from typing import Any

from pydantic import BaseModel, Field, field_validator

from app.schemas.legal_report import LegalRiskReport


class AgentSkillChatRequest(BaseModel):
    skill: str = Field(min_length=1, max_length=200)
    question: str = Field(min_length=1, max_length=8000)
    top_k: int = Field(default=5, ge=1, le=20)
    context: dict[str, Any] = Field(default_factory=dict)

    @field_validator("skill", "question")
    @classmethod
    def fields_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("field must not be blank")
        return value


class AgentSkillChatResponse(BaseModel):
    skill: str
    analysis: LegalRiskReport
    sources: list[dict[str, Any]]
