from typing import Any

from pydantic import BaseModel, Field, field_validator


class AgentDebugRequest(BaseModel):
    question: str = Field(min_length=1, max_length=8000)
    top_k: int = Field(default=5, ge=1, le=20)

    @field_validator("question")
    @classmethod
    def question_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("question must not be blank")
        return value


class AgentDebugResponse(BaseModel):
    question: str
    route: str
    tool: str | None
    skill: str
    stages: list[str]
    sources: list[dict[str, Any]]
    answer: str
