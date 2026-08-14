"""Agent execution observability endpoint."""

from fastapi import APIRouter, Depends, HTTPException, status
from langchain_core.runnables import Runnable

from app.agent.graph import create_initial_agent_state
from app.api.agent_chat import get_agent_graph
from app.core.security import get_internal_user_id
from app.schemas.agent_debug import AgentDebugRequest, AgentDebugResponse
from app.services.llm_service import LLMServiceError

router = APIRouter(prefix="/agent", tags=["agent-debug"])


@router.post("/debug", response_model=AgentDebugResponse)
async def agent_debug(
    request: AgentDebugRequest,
    user_id: str = Depends(get_internal_user_id),
    graph: Runnable = Depends(get_agent_graph),
) -> AgentDebugResponse:
    try:
        state = await graph.ainvoke(create_initial_agent_state(request.question, user_id, request.top_k))
    except LLMServiceError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="AI model service is temporarily unavailable") from exc
    return AgentDebugResponse(
        question=state["question"], route=state["selected_route"], tool=state.get("selected_tool"),
        skill=state.get("skill_name", ""), stages=state.get("stages", []),
        sources=[document.get("metadata", {}) for document in state.get("retrieved_documents", [])],
        answer=state["answer"],
    )
