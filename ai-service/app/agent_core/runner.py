"""Trusted production entry point for the bounded Agent Core graph."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any, Protocol
from uuid import uuid4

from app.agent_core.errors import AgentCoreError, AgentCoreExecutionError
from app.agent_core.graph import build_agent_core_graph
from app.agent_core.nodes.evidence_collector import EvidenceCollector
from app.agent_core.nodes.legal_reasoner import LegalReasoner
from app.agent_core.nodes.planner import Planner
from app.agent_core.nodes.verifier import SemanticVerifier
from app.agent_core.profiles import COMMERCIAL_LEGAL_REVIEW_PROFILE
from app.agent_core.schemas import AgentRunMode, AgentRuntimeContext, VerifiedAgentResult
from app.agent_core.state import AgentState, create_agent_state
from app.agent_core.tools.contract_evidence_search import ContractEvidenceSearchTool
from app.agent_core.tools.contract_metadata import (
    MetadataProvider,
    VectorStoreMetadataProvider,
)
from app.agent_core.tools.registry import ToolRegistry
from app.rag.retriever import DocumentRetriever
from app.services.llm_service import LLMService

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
    ) -> None:
        self._graph = graph
        self._run_id_factory = run_id_factory or (lambda: str(uuid4()))

    @classmethod
    def from_services(
        cls,
        *,
        retriever: DocumentRetriever,
        llm_service: LLMService,
        metadata_provider: MetadataProvider | None = None,
        run_id_factory: Callable[[], str] | None = None,
    ) -> AgentCoreRunner:
        """Wire existing Retriever, Chroma metadata, and one shared LLMService."""

        provider = metadata_provider or VectorStoreMetadataProvider(
            retriever.vector_store
        )
        registry = ToolRegistry()
        registry.register(ContractEvidenceSearchTool(retriever))
        from app.agent_core.tools.contract_metadata import ContractMetadataTool

        registry.register(ContractMetadataTool(provider))
        graph = build_agent_core_graph(
            planner=Planner(llm_service),
            evidence_collector=EvidenceCollector(registry),
            legal_reasoner=LegalReasoner(llm_service),
            verifier=SemanticVerifier(llm_service),
        )
        return cls(graph, run_id_factory=run_id_factory)

    async def run(
        self,
        *,
        user_id: str | int,
        document_id: str,
        question: str,
        skill: str = COMMERCIAL_LEGAL_REVIEW_PROFILE.name,
    ) -> VerifiedAgentResult:
        """Run with fixed system limits; callers cannot supply runtime budgets."""

        if skill != COMMERCIAL_LEGAL_REVIEW_PROFILE.name:
            raise AgentCoreExecutionError("Agent Core skill is not supported")
        owner = _trusted_numeric_user_id(user_id)
        scoped_document_id = document_id.strip()
        if not scoped_document_id:
            raise AgentCoreExecutionError("document_id is required for Agent Core")

        runtime = AgentRuntimeContext(
            run_id=self._run_id_factory(),
            user_id=owner,
            document_id=scoped_document_id,
            skill=skill,
            mode=AgentRunMode.BATCH_REVIEW,
            max_retries=AGENT_CORE_MAX_RETRIES,
            max_tool_calls=AGENT_CORE_MAX_TOOL_CALLS,
            max_evidence=AGENT_CORE_MAX_EVIDENCE,
        )
        state = create_agent_state(
            runtime=runtime,
            question=question,
            skill_profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
        )
        try:
            result = await self._graph.ainvoke(state)
        except AgentCoreError:
            logger.warning(
                "Agent Core run failed (run_id=%s, document_id=%s, skill=%s)",
                runtime.run_id,
                runtime.document_id,
                runtime.skill,
            )
            raise
        except Exception as exc:
            logger.exception(
                "Agent Core execution failed (run_id=%s, document_id=%s, skill=%s)",
                runtime.run_id,
                runtime.document_id,
                runtime.skill,
            )
            raise AgentCoreExecutionError("Agent Core execution failed") from exc

        final_result = result.get("final_result")
        if not isinstance(final_result, VerifiedAgentResult):
            raise AgentCoreExecutionError("Agent Core returned no verified result")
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
