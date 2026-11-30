from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.legal_report import LegalRiskReport


class AgentSkillChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    skill: str = Field(min_length=1, max_length=200)
    question: str = Field(min_length=1, max_length=8000)
    top_k: int = Field(default=5, ge=1, le=20)
    context: dict[str, Any] = Field(default_factory=dict)
    skill_id: str = "generic"
    review_mode: str = "comprehensive"
    focus_dimensions: list[Any] = Field(default_factory=list)
    custom_topics: list[Any] = Field(default_factory=list)

    @field_validator("skill", "question")
    @classmethod
    def fields_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("field must not be blank")
        return value


class ReviewDimensionOption(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    label: str


class SceneSkillOption(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    label: str
    review_dimensions: list[ReviewDimensionOption]
    professional: bool


class ReviewModeOption(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    label: str
    description: str
    requires_focus_dimensions: bool
    allows_custom_topics: bool


class ReviewOptionsResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    skills: list[SceneSkillOption]
    review_modes: list[ReviewModeOption]


class AgentSkillChatResponse(BaseModel):
    skill: str
    analysis: LegalRiskReport
    sources: list[dict[str, Any]]
