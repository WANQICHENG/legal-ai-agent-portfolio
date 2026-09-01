"""Trusted production entry point for the bounded Agent Core graph."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any, Protocol
from uuid import uuid4

from app.agent_core.errors import AgentCoreError, AgentCoreExecutionError
from app.agent_core.execution_trace import (
    DEFAULT_AGENT_EXECUTION_TRACE_STORE,
    AgentExecutionTraceStore,
    AgentRunTrace,
)
from app.agent_core.llm_metrics import (
    DEFAULT_LLM_METRICS_STORE,
    AgentRunMetrics,
    LLMMetricsStore,
    MetricsInstrumentedLLM,
)
from app.agent_core.graph import build_agent_core_graph
from app.agent_core.nodes.evidence_collector import EvidenceCollector
from app.agent_core.nodes.legal_reasoner import LegalReasoner
from app.agent_core.nodes.legal_retrieval import LegalRetrievalNode
from app.agent_core.nodes.planner import Planner
from app.agent_core.nodes.skill_execution import SkillExecutionNode
from app.agent_core.nodes.skill_selection import SkillSelectionNode
from app.agent_core.nodes.verifier import SemanticVerifier
from app.agent_core.profiles import COMMERCIAL_LEGAL_REVIEW_PROFILE
from app.agent_core.schemas import (
    AgentProfessionalPolicy,
    AgentReviewExecutionPolicy,
    AgentRunMode,
    AgentRuntimeContext,
    VerifiedAgentResult,
)
from app.agent_core.state import AgentState, create_agent_state
from app.agent_core.tools.contract_evidence_search import ContractEvidenceSearchTool
from app.agent_core.tools.contract_metadata import (
    MetadataProvider,
    VectorStoreMetadataProvider,
)
from app.agent_core.tools.registry import ToolRegistry
from app.rag.retriever import DocumentRetriever
from app.services.llm_service import LLMService
from legal_knowledge.retriever import LegalRetriever
from legal_skills.service import (
    LegalSkillExecutionService,
    build_default_execution_service,
)
from legal_skills.professional_policy import (
    DEFAULT_PROFESSIONAL_POLICY_REGISTRY,
    ProfessionalSkillPolicyError,
)
from legal_skills.runtime_context import AgentExecutionContext
from legal_skills.review_mode import (
    DEFAULT_REVIEW_MODE_RESOLVER,
    ReviewMode,
    ReviewModeResolutionError,
)

logger = logging.getLogger(__name__)

AGENT_CORE_MAX_RETRIES = 1
AGENT_CORE_MAX_TOOL_CALLS = 8
AGENT_CORE_MAX_EVIDENCE = 20


class AgentGraph(Protocol):
    async def ainvoke(self, input: AgentState) -> dict[str, Any]: ...


class AgentCoreRunner:
    """Create trusted runtime state and execute a pre-wired Agent Core graph."""

    def __init__(
        self,
        graph: AgentGraph,
        *,
        run_id_factory: Callable[[], str] | None = None,
        execution_trace_store: AgentExecutionTraceStore | None = None,
        llm_metrics_store: LLMMetricsStore | None = None,
    ) -> None:
        self._graph = graph
        self._run_id_factory = run_id_factory or (lambda: str(uuid4()))
        self._llm_metrics_store = llm_metrics_store or DEFAULT_LLM_METRICS_STORE
        self._execution_trace_store = (
            execution_trace_store or DEFAULT_AGENT_EXECUTION_TRACE_STORE
        )
        self._execution_trace_store.attach_llm_metrics_store(
            self._llm_metrics_store
        )

    @classmethod
    def from_services(
        cls,
        *,
        retriever: DocumentRetriever,
        llm_service: LLMService,
        legal_retriever: LegalRetriever | None = None,
        legal_skill_service: LegalSkillExecutionService | None = None,
        metadata_provider: MetadataProvider | None = None,
        run_id_factory: Callable[[], str] | None = None,
        execution_trace_store: AgentExecutionTraceStore | None = None,
        llm_metrics_store: LLMMetricsStore | None = None,
    ) -> AgentCoreRunner:
        """Wire existing Retriever, Chroma metadata, and one shared LLMService."""

        provider = metadata_provider or VectorStoreMetadataProvider(
            retriever.vector_store
        )
        metrics_store = llm_metrics_store or DEFAULT_LLM_METRICS_STORE
        trace_store = (
            execution_trace_store or DEFAULT_AGENT_EXECUTION_TRACE_STORE
        )
        trace_store.attach_llm_metrics_store(metrics_store)
        instrumented_llm = MetricsInstrumentedLLM(llm_service, metrics_store)
        registry = ToolRegistry()
        registry.register(ContractEvidenceSearchTool(retriever))
        from app.agent_core.tools.contract_metadata import ContractMetadataTool

        registry.register(ContractMetadataTool(provider))
        skill_service = legal_skill_service or build_default_execution_service()
        graph = build_agent_core_graph(
            planner=Planner(instrumented_llm),
            evidence_collector=EvidenceCollector(registry),
            legal_reasoner=LegalReasoner(instrumented_llm),
            verifier=SemanticVerifier(instrumented_llm),
            legal_retrieval=(
                LegalRetrievalNode(legal_retriever)
                if legal_retriever is not None
                else None
            ),
            skill_selection=SkillSelectionNode(),
            skill_execution=SkillExecutionNode(skill_service),
            execution_trace_store=trace_store,
        )
        return cls(
            graph,
            run_id_factory=run_id_factory,
            execution_trace_store=trace_store,
            llm_metrics_store=metrics_store,
        )

    async def run(
        self,
        *,
        user_id: str | int,
        document_id: str,
        question: str,
        skill: str = COMMERCIAL_LEGAL_REVIEW_PROFILE.name,
        execution_context: AgentExecutionContext | None = None,
    ) -> VerifiedAgentResult:
        """Run with fixed system limits; callers cannot supply runtime budgets."""

        if skill != COMMERCIAL_LEGAL_REVIEW_PROFILE.name:
            raise AgentCoreExecutionError("Agent Core skill is not supported")
        owner = _trusted_numeric_user_id(user_id)
        scoped_document_id = document_id.strip()
        if not scoped_document_id:
            raise AgentCoreExecutionError("document_id is required for Agent Core")

        if execution_context is not None and not isinstance(
            execution_context, AgentExecutionContext
        ):
            raise AgentCoreExecutionError("execution_context is invalid")
        run_id = (
            execution_context.request_id
            if execution_context is not None
            else self._run_id_factory()
        )

        runtime = AgentRuntimeContext(
            run_id=run_id,
            user_id=owner,
            document_id=scoped_document_id,
            skill=skill,
            mode=AgentRunMode.BATCH_REVIEW,
            max_retries=AGENT_CORE_MAX_RETRIES,
            max_tool_calls=AGENT_CORE_MAX_TOOL_CALLS,
            max_evidence=AGENT_CORE_MAX_EVIDENCE,
            professional_policy=_runtime_professional_policy(execution_context),
            review_execution_policy=_runtime_review_execution_policy(
                execution_context
            ),
        )
        state = create_agent_state(
            runtime=runtime,
            question=question,
            skill_profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
        )
        self._execution_trace_store.start_run(runtime.run_id)
        if execution_context is not None:
            logger.info(
                "AGENT_SKILL_CONTEXT run_id=%s skill_context_id=%s "
                "skill_id=%s skill_version=%s policy_version=%s "
                "review_dimensions=%d legal_scopes=%d",
                runtime.run_id,
                execution_context.skill_context_id,
                execution_context.skill_id,
                execution_context.skill_version,
                (
                    execution_context.professional_policy.policy_version
                    if execution_context.professional_policy is not None
                    else "none"
                ),
                (
                    len(execution_context.professional_policy.review_dimensions)
                    if execution_context.professional_policy is not None
                    else 0
                ),
                (
                    len(execution_context.professional_policy.legal_retrieval_scope)
                    if execution_context.professional_policy is not None
                    else 0
                ),
            )
        if (
            execution_context is not None
            and execution_context.review_execution_policy is not None
        ):
            review_policy = execution_context.review_execution_policy
            logger.info(
                "AGENT_REVIEW_MODE run_id=%s review_mode=%s perspective=%s "
                "focus_dimensions=%s custom_topic_count=%d",
                runtime.run_id,
                review_policy.review_mode.value,
                review_policy.perspective.value,
                ",".join(review_policy.effective_review_dimensions),
                len(review_policy.custom_topics),
            )
        try:
            result = await self._graph.ainvoke(state)
            final_result = result.get("final_result")
            if not isinstance(final_result, VerifiedAgentResult):
                raise AgentCoreExecutionError("Agent Core returned no verified result")
        except AgentCoreError:
            self._execution_trace_store.finish_run(runtime.run_id, status="failed")
            logger.warning(
                "Agent Core run failed (run_id=%s, document_id=%s, skill=%s)",
                runtime.run_id,
                runtime.document_id,
                runtime.skill,
            )
            raise
        except Exception as exc:
            self._execution_trace_store.finish_run(runtime.run_id, status="failed")
            logger.error(
                "Agent Core execution failed (run_id=%s, document_id=%s, skill=%s)",
                runtime.run_id,
                runtime.document_id,
                runtime.skill,
            )
            raise AgentCoreExecutionError("Agent Core execution failed") from exc
        except BaseException:
            self._execution_trace_store.finish_run(runtime.run_id, status="failed")
            raise

        self._execution_trace_store.finish_run(runtime.run_id, status="success")
        logger.info(
            "Agent Core run completed "
            "(run_id=%s, document_id=%s, skill=%s, mode=%s, tool_calls=%d, "
            "evidence=%d, verified_issues=%d, retries=%d)",
            runtime.run_id,
            runtime.document_id,
            runtime.skill,
            runtime.mode.value,
            int(result.get("tool_call_count", 0)),
            len(result.get("evidence_pool", [])),
            len(final_result.issues),
            int(result.get("retry_count", 0)),
        )
        return final_result

    def get_execution_trace(self, run_id: str) -> AgentRunTrace | None:
        return self._execution_trace_store.get(run_id)

    def get_run_metrics(self, run_id: str) -> AgentRunMetrics:
        return self._llm_metrics_store.aggregate(run_id)


def _runtime_professional_policy(
    execution_context: AgentExecutionContext | None,
) -> AgentProfessionalPolicy | None:
    if execution_context is None or execution_context.professional_policy is None:
        return None
    policy = execution_context.professional_policy
    try:
        registered = DEFAULT_PROFESSIONAL_POLICY_REGISTRY.get(
            policy.skill_id,
            policy.skill_version,
        )
    except ProfessionalSkillPolicyError as exc:
        raise AgentCoreExecutionError(
            "professional Skill policy is not registered"
        ) from exc
    if registered != policy:
        raise AgentCoreExecutionError(
            "professional Skill policy does not match registered policy"
        )
    return AgentProfessionalPolicy(
        skill_id=policy.skill_id,
        skill_version=policy.skill_version,
        policy_version=policy.policy_version,
        review_dimensions=policy.review_dimensions,
        risk_taxonomy=policy.risk_taxonomy,
        contract_retrieval_scope=policy.contract_retrieval_scope,
        legal_retrieval_scope=policy.legal_retrieval_scope,
        required_review_topics=policy.required_review_topics,
        recommendation_policy=policy.recommendation_policy,
        legal_basis_insufficient_allowed=policy.legal_basis_insufficient_allowed,
    )


def _runtime_review_execution_policy(
    execution_context: AgentExecutionContext | None,
) -> AgentReviewExecutionPolicy | None:
    if execution_context is None or execution_context.review_execution_policy is None:
        return None
    if execution_context.professional_policy is None:
        raise AgentCoreExecutionError(
            "Review Mode requires a professional Skill policy"
        )
    base_policy = execution_context.professional_policy
    review_policy = execution_context.review_execution_policy
    try:
        mode = review_policy.review_mode
        resolved = DEFAULT_REVIEW_MODE_RESOLVER.resolve(
            mode_id=mode,
            mode_version=review_policy.review_mode_version,
            skill_policy=base_policy,
            focus_dimensions=(
                review_policy.effective_review_dimensions
                if mode is ReviewMode.CLAUSE_FOCUSED
                else None
            ),
            custom_topics=(
                review_policy.custom_topics
                if mode is ReviewMode.CUSTOM
                else None
            ),
        )
        registered_composition = DEFAULT_REVIEW_MODE_RESOLVER.compose(
            base_policy,
            resolved,
        )
    except (ReviewModeResolutionError, TypeError, ValueError) as exc:
        raise AgentCoreExecutionError(
            "Review Mode policy is not registered"
        ) from exc
    if registered_composition != review_policy:
        raise AgentCoreExecutionError(
            "Review Mode policy does not match registered composition"
        )
    return AgentReviewExecutionPolicy(
        skill_id=review_policy.skill_id,
        skill_version=review_policy.skill_version,
        review_mode=review_policy.review_mode.value,
        review_mode_version=review_policy.review_mode_version,
        perspective=review_policy.perspective.value,
        effective_review_dimensions=review_policy.effective_review_dimensions,
        effective_risk_taxonomy=review_policy.effective_risk_taxonomy,
        contract_retrieval_scope=review_policy.contract_retrieval_scope,
        legal_scope=review_policy.legal_scope,
        recommendation_focus=review_policy.recommendation_focus,
        authorized_recommendation_policy=(
            review_policy.authorized_recommendation_policy
        ),
        custom_topics=review_policy.custom_topics,
    )


def _trusted_numeric_user_id(user_id: str | int) -> int:
    try:
        owner = int(str(user_id).strip())
    except (TypeError, ValueError) as exc:
        raise AgentCoreExecutionError(
            "Agent Core requires a numeric authenticated user ID"
        ) from exc
    if owner <= 0:
        raise AgentCoreExecutionError(
            "Agent Core requires a positive authenticated user ID"
        )
    return owner
