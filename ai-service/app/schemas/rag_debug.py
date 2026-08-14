from typing import Any

from pydantic import BaseModel, Field, field_validator


class RagDebugSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)

    @field_validator("query")
    @classmethod
    def query_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("query must not be blank")
        return value


class RagDebugSearchItem(BaseModel):
    score: float
    content: str
    metadata: dict[str, Any]


class RagDebugSearchResponse(BaseModel):
    query: str
    top_k: int
    results: list[RagDebugSearchItem]
