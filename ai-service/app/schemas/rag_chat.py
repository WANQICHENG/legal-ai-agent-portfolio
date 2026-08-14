from pydantic import AliasChoices, BaseModel, Field, field_validator


class RagChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=8000, validation_alias=AliasChoices("question", "message"))
    top_k: int = Field(default=5, ge=1, le=20)

    @field_validator("question")
    @classmethod
    def validate_question(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("field must not be blank")
        return value


class RagChatResponse(BaseModel):
    answer: str
