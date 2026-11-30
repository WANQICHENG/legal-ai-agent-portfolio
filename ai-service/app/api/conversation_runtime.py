from fastapi import APIRouter, Depends, HTTPException, status

from app.agent_core.errors import AgentCoreError
from app.api.agent_skill import get_skill_execution_service
from app.core.security import get_internal_user_id
from app.schemas.agent_skill import AgentSkillChatResponse
from app.schemas.conversation import ConversationAgentChatRequest
from app.services.llm_service import LLMServiceError
from app.skill.bootstrap import CONTRACT_REVIEW_SKILL_NAME, ensure_contract_review_skill
from app.skill.executor import SkillExecutor
from app.skill.executors.contract_review_executor import (
    ContractReviewOutputError,
    ContractReviewScopeError,
)
from app.skill.registry import get_skill_definition
from legal_skills.approval_runtime import (
    DEFAULT_APPROVAL_GATE,
    ApprovalRuntimeContext,
    ApprovalRuntimeError,
    ApprovalRuntimeStatus,
)
from legal_skills.finding_memory import (
    FindingMemoryContext,
    FindingMemoryItem,
    FindingMemoryValidationError,
)
from legal_skills.conversation_runtime import (
    ConversationContext,
    ConversationRuntimeAdapter,
    ConversationRuntimeError,
)
from legal_skills.product_integration import ProductReviewError, SCENE_SKILL_VERSION, product_review_options
from legal_skills.resolver import SkillResolutionError
from legal_skills.review_mode import ReviewModeResolutionError


router = APIRouter(prefix="/agent/conversation", tags=["agent-conversation"])


@router.get("/configuration")
async def conversation_configuration(
    user_id: str = Depends(get_internal_user_id),
) -> dict[str, object]:
    """Internal bootstrap metadata only; no executor, prompt or model access."""
    options = product_review_options()
    return {
        "skill_version": SCENE_SKILL_VERSION,
        "skills": [item["id"] for item in options["skills"] if item["professional"]],
        "review_modes": [item["id"] for item in options["review_modes"] if item["id"] != "custom"],
    }


@router.post("/chat", response_model=AgentSkillChatResponse)
async def conversation_agent_chat(
    request: ConversationAgentChatRequest,
    user_id: str = Depends(get_internal_user_id),
    executor: SkillExecutor = Depends(get_skill_execution_service),
) -> AgentSkillChatResponse:
    try:
        DEFAULT_APPROVAL_GATE.require_executable(
            ApprovalRuntimeContext(
                status=ApprovalRuntimeStatus(request.approval.status),
                approval_id=request.approval.approval_id,
                requested_action=request.approval.requested_action,
            )
        )
    except ApprovalRuntimeError as exc:
        status_code = (
            status.HTTP_400_BAD_REQUEST
            if exc.code.value == "INVALID_APPROVAL_CONTEXT"
            else status.HTTP_409_CONFLICT
        )
        raise HTTPException(
            status_code=status_code,
            detail={
                "code": exc.code.value,
                "message": "Approval does not permit Agent execution",
            },
        ) from exc

    try:
        restored = ConversationRuntimeAdapter().adapt(
            ConversationContext(
                conversation_id=request.conversation_id,
                agent_run_id=request.agent_run_id,
                skill_id=request.skill_id,
                skill_version=request.skill_version,
                review_mode=request.review_mode,
                focus_dimensions=tuple(request.focus_dimensions),
                custom_topics=tuple(request.custom_topics),
                finding_memory=FindingMemoryContext(
                    verified_findings=tuple(
                        FindingMemoryItem(
                            finding_id=item.finding_id,
                            risk_category=item.risk_category,
                            severity=item.severity,
                            status=item.status,
                            evidence_references=tuple(item.evidence_references),
                            legal_citation_references=tuple(
                                item.legal_citation_references
                            ),
                        )
                        for item in request.finding_memory.verified_findings
                    )
                ),
            )
        )
    except (ConversationRuntimeError, FindingMemoryValidationError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": (
                    exc.code.value
                    if isinstance(exc, ConversationRuntimeError)
                    else "INVALID_FINDING_MEMORY"
                ),
                "message": "Invalid Conversation runtime configuration",
            },
        ) from exc
    except (SkillResolutionError, ReviewModeResolutionError, ProductReviewError) as exc:
        code = exc.code.value
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": code,
                "message": "Invalid Skill or Review Mode configuration",
            },
        ) from exc

    definition = (
        ensure_contract_review_skill()
        if request.skill == CONTRACT_REVIEW_SKILL_NAME
        else get_skill_definition(request.skill)
    )
    if definition is None:
        raise HTTPException(status_code=404, detail="Skill definition not found")
    try:
        result = await executor.execute(
            definition,
            request.question,
            {
                **request.context,
                "user_id": user_id,
                "top_k": request.top_k,
                "execution_context": restored.execution_context,
            },
        )
    except LookupError as exc:
        raise HTTPException(status_code=501, detail=str(exc)) from exc
    except ContractReviewScopeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ContractReviewOutputError as exc:
        raise HTTPException(
            status_code=502,
            detail="AI model returned an invalid legal risk report",
        ) from exc
    except LLMServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI model service is temporarily unavailable",
        ) from exc
    except AgentCoreError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Agent contract review failed",
        ) from exc
    return AgentSkillChatResponse(
        skill=result.skill,
        analysis=result.analysis,
        sources=result.sources,
    )


# Natural-language follow-ups share existing persistence/approval/Skill scope,
# but never execute the comprehensive LegalRiskReport workflow.
from app.schemas.follow_up import FollowUpRequest, FollowUpAnswer
from app.services.follow_up_answer_service import FollowUpAnswerService
from app.api.chat import get_llm_service
from app.api.rag_chat import get_retriever
from app.skill.executors.contract_review_executor import _default_legal_retriever
from legal_skills.professional_policy import law_names_for_scope


def get_follow_up_service(retriever=Depends(get_retriever), llm=Depends(get_llm_service)):
    return FollowUpAnswerService(retriever, _default_legal_retriever(), llm)


@router.post("/follow-up", response_model=FollowUpAnswer)
async def conversation_follow_up(
    request: FollowUpRequest,
    user_id: str = Depends(get_internal_user_id),
    service: FollowUpAnswerService = Depends(get_follow_up_service),
) -> FollowUpAnswer:
    try:
        DEFAULT_APPROVAL_GATE.require_executable(ApprovalRuntimeContext(
            status=ApprovalRuntimeStatus(request.approval.status),
            approval_id=request.approval.approval_id,
            requested_action=request.approval.requested_action,
        ))
    except ApprovalRuntimeError as exc:
        raise HTTPException(status_code=409, detail="Approval does not permit follow-up") from exc
    try:
        restored = ConversationRuntimeAdapter().adapt(ConversationContext(
            conversation_id=request.conversation_id, agent_run_id=request.agent_run_id,
            skill_id=request.skill_id, skill_version=request.skill_version,
            review_mode=request.review_mode, focus_dimensions=tuple(request.focus_dimensions),
            custom_topics=tuple(request.custom_topics),
        ))
        selection = restored.execution_context
        policy = selection.review_execution_policy
        scope = law_names_for_scope(policy.legal_scope) if policy is not None else ()
        return await service.answer(request, user_id, scope)
    except (ConversationRuntimeError, SkillResolutionError, ReviewModeResolutionError, ProductReviewError) as exc:
        raise HTTPException(status_code=400, detail="Invalid follow-up scope") from exc
    except (LLMServiceError, ValueError, TypeError) as exc:
        raise HTTPException(status_code=502, detail="Follow-up answer is unavailable") from exc
