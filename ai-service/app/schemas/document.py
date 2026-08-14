"""Request and response models for user-isolated document RAG endpoints."""

from typing import Any

from pydantic import BaseModel, Field, field_validator


class DocumentUploadResponse(BaseModel):
    document_id: str
    filename: str
    chunks: int


class DocumentSummary(BaseModel):
    document_id: str
    user_id: str
    filename: str
    uploaded_at: str | None
    chunk_count: int


class DocumentDeleteResponse(BaseModel):
    document_id: str
    deleted_chunks: int


class DocumentSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)

    @field_validator("query")
    @classmethod
    def query_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("query must not be blank")
        return value


class DocumentSearchResult(BaseModel):
    content: str
    metadata: dict[str, Any]
