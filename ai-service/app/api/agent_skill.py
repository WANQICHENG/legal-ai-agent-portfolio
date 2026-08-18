from fastapi import APIRouter, Depends, HTTPException, status

from app.agent_core.errors import AgentCoreError
from app.api.chat import get_llm_service
from app.api.rag_chat import get_retriever
from app.core.security import get_internal_user_id
from app.rag.retriever import DocumentRetriever
from app.schemas.agent_skill import AgentSkillChatRequest, AgentSkillChatResponse
from app.services.llm_service import LLMService, LLMServiceError
from app.skill.bootstrap import CONTRACT_REVIEW_SKILL_NAME, ensure_contract_review_skill
from app.skill.executor import SkillExecutor
from app.skill.executors.contract_review_executor import (
    ContractReviewOutputError,
    ContractReviewScopeError,
)
from app.skill.registry import get_skill_definition

router = APIRouter(prefix="/agent/skill", tags=["agent-skill"])


def get_skill_execution_service(retriever: DocumentRetriever = Depends(get_retriever), llm_service: LLMService = Depends(get_llm_service)) -> SkillExecutor:
    return SkillExecutor(retriever, llm_service)


@router.post("/chat", response_model=AgentSkillChatResponse)
async def agent_skill_chat(
    request: AgentSkillChatRequest,
    user_id: str = Depends(get_internal_user_id),
    executor: SkillExecutor = Depends(get_skill_execution_service),
) -> AgentSkillChatResponse:
    definition = ensure_contract_review_skill() if request.skill == CONTRACT_REVIEW_SKILL_NAME else get_skill_definition(request.skill)
    if definition is None:
        raise HTTPException(status_code=404, detail="Skill definition not found")
    try:
        result = await executor.execute(
            definition,
            request.question,
            {**request.context, "user_id": user_id, "top_k": request.top_k},
        )
    except LookupError as exc:
        raise HTTPException(status_code=501, detail=str(exc)) from exc
    except ContractReviewScopeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ContractReviewOutputError as exc:
        raise HTTPException(status_code=502, detail="AI model returned an invalid legal risk report") from exc
    except LLMServiceError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="AI model service is temporarily unavailable") from exc
    except AgentCoreError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Agent contract review failed",
        ) from exc
    return AgentSkillChatResponse(skill=result.skill, analysis=result.analysis, sources=result.sources)
