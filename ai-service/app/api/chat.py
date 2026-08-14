from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.config import get_settings
from app.schemas.chat_request import ChatRequest
from app.schemas.chat_response import ChatResponse
from app.services.llm_service import (
    LLMConfigurationError,
    LLMService,
    LLMServiceError,
)

router = APIRouter(tags=["chat"])


@lru_cache
def _build_llm_service() -> LLMService:
    return LLMService(get_settings())


def get_llm_service() -> LLMService:
    try:
        return _build_llm_service()
    except LLMConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc


@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    llm_service: LLMService = Depends(get_llm_service),
) -> ChatResponse:
    try:
        answer = await llm_service.chat(request.message)
    except LLMServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI model service is temporarily unavailable",
        ) from exc

    return ChatResponse(answer=answer)
