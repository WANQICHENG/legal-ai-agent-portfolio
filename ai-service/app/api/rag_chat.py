from fastapi import APIRouter, Depends, HTTPException, status

from app.api.chat import get_llm_service
from app.api.document import get_vector_store
from app.core.security import get_internal_user_id
from app.rag.chat_chain import RagChatService
from app.rag.retriever import DocumentRetriever
from app.rag.vector_store import ChromaVectorStore
from app.schemas.rag_chat import RagChatRequest, RagChatResponse
from app.services.llm_service import LLMService, LLMServiceError

router = APIRouter(prefix="/rag", tags=["rag"])


def get_retriever(vector_store: ChromaVectorStore = Depends(get_vector_store)) -> DocumentRetriever:
    return DocumentRetriever(vector_store)


@router.post("/chat", response_model=RagChatResponse)
async def rag_chat(
    request: RagChatRequest,
    user_id: str = Depends(get_internal_user_id),
    retriever: DocumentRetriever = Depends(get_retriever),
    llm_service: LLMService = Depends(get_llm_service),
) -> RagChatResponse:
    try:
        answer = await RagChatService(retriever, llm_service).answer(request.question, user_id, request.top_k)
    except LLMServiceError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="AI model service is temporarily unavailable") from exc
    return RagChatResponse(answer=answer)
