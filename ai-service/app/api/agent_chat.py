"""LangGraph Agent chat endpoint."""

from fastapi import APIRouter, Depends, HTTPException, status
from langchain_core.runnables import Runnable

from app.agent.graph import build_agent_graph, create_initial_agent_state
from app.api.chat import get_llm_service
from app.api.rag_chat import get_retriever
from app.core.security import get_internal_user_id
from app.rag.retriever import DocumentRetriever
from app.schemas.agent_chat import AgentChatRequest, AgentChatResponse
from app.services.llm_service import LLMService, LLMServiceError

router = APIRouter(prefix="/agent", tags=["agent"])


def get_agent_graph(retriever: DocumentRetriever = Depends(get_retriever), llm_service: LLMService = Depends(get_llm_service)) -> Runnable:
    return build_agent_graph(retriever=retriever, llm_service=llm_service)


@router.post("/chat", response_model=AgentChatResponse)
async def agent_chat(
    request: AgentChatRequest,
    user_id: str = Depends(get_internal_user_id),
    graph: Runnable = Depends(get_agent_graph),
) -> AgentChatResponse:
    try:
        result = await graph.ainvoke(create_initial_agent_state(request.question, user_id, request.top_k))
    except LLMServiceError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="AI model service is temporarily unavailable") from exc
    return AgentChatResponse(answer=result["answer"])
