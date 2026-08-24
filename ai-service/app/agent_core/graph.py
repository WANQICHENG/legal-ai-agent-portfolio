"""Independent bounded LangGraph for Agent Core v2 Phase 1B tests."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any, Literal

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from app.agent_core.evidence_adapter import EvidenceMergeNode
from app.agent_core.execution_trace import AgentExecutionTraceStore
from app.agent_core.llm_metrics import llm_metric_context
from app.agent_core.nodes.evidence_collector import EvidenceCollector
from app.agent_core.nodes.legal_retrieval import LegalRetrievalNode
from app.agent_core.nodes.legal_reasoner import LegalReasoner
from app.agent_core.nodes.planner import Planner
from app.agent_core.nodes.skill_execution import SkillExecutionNode
from app.agent_core.nodes.skill_selection import SkillSelectionNode
from app.agent_core.nodes.verifier import SemanticVerifier
from app.agent_core.state import AgentState
from app.agent_core.tracing import NodeTrace, elapsed_ms, trace_started


def build_agent_core_graph(
    *,
    planner: Planner,
    evidence_collector: EvidenceCollector,
    legal_reasoner: LegalReasoner,
    verifier: SemanticVerifier,
    legal_retrieval: LegalRetrievalNode | None = None,
    evidence_merger: EvidenceMergeNode | None = None,
    skill_selection: SkillSelectionNode | None = None,
    skill_execution: SkillExecutionNode | None = None,
    execution_trace_store: AgentExecutionTraceStore | None = None,
) -> CompiledStateGraph:
    """Compile the bounded graph without connecting it to any FastAPI route."""

    if (skill_selection is None) != (skill_execution is None):
        raise ValueError(
            "skill_selection and skill_execution must be configured together"
        )

    async def planner_operation(state: AgentState) -> dict[str, Any]:
        started_at = trace_started()
        plan = await planner.plan(
            question=state["question"],
            skill_profile=state["skill_profile"],
            runtime=state["runtime"],
        )
        return {
            "plan": plan,
            "node_trace": [
                *state["node_trace"],
                NodeTrace(
                    node="planner",
                    status="success",
                    duration_ms=elapsed_ms(started_at),
                    summary=f"intent={plan.intent}, step_count={len(plan.steps)}",
                ),
            ],
        }

    async def traced_node(
        state: AgentState,
        node_name: str,
        operation: Callable[[AgentState], Awaitable[dict[str, Any]]],
    ) -> dict[str, Any]:
        if execution_trace_store is None:
            return await operation(state)
        run_id = state["runtime"].run_id
        execution_trace_store.start_node(run_id, node_name)
        try:
            with llm_metric_context(run_id, node_name):
                result = await operation(state)
        except BaseException as exc:
            execution_trace_store.fail_node(run_id, node_name, exc)
            raise
        execution_trace_store.complete_node(run_id, node_name)
        return result

    async def planner_node(state: AgentState) -> dict[str, Any]:
        return await traced_node(state, "planner", planner_operation)

    async def skill_selection_node(state: AgentState) -> dict[str, Any]:
        assert skill_selection is not None
        return await traced_node(
            state, "skill_selection", skill_selection.select
        )

    async def skill_execution_node(state: AgentState) -> dict[str, Any]:
        assert skill_execution is not None
        return await traced_node(
            state, "skill_execution", skill_execution.execute
        )

    async def reasoner_node(state: AgentState) -> dict[str, Any]:
        return await traced_node(state, "legal_reasoner", legal_reasoner.reason)

    async def verifier_node(state: AgentState) -> dict[str, Any]:
        return await traced_node(state, "verifier", verifier.verify)

    graph = StateGraph(AgentState)
    graph.add_node("planner", planner_node)
    graph.add_node("evidence_collector", evidence_collector.collect)
    if skill_selection is not None:
        graph.add_node("skill_selection", skill_selection_node)
        graph.add_node("skill_execution", skill_execution_node)
    graph.add_node("legal_reasoner", reasoner_node)
    graph.add_node("verifier", verifier_node)
    graph.add_edge(START, "planner")
    if skill_selection is None:
        graph.add_edge("planner", "evidence_collector")
    else:
        graph.add_edge("planner", "skill_selection")
        graph.add_edge("skill_selection", "evidence_collector")
    if legal_retrieval is None:
        graph.add_edge(
            "evidence_collector",
            "legal_reasoner" if skill_execution is None else "skill_execution",
        )
    else:
        merger = evidence_merger or EvidenceMergeNode()
        graph.add_node("legal_retrieval", legal_retrieval.retrieve)
        graph.add_node("evidence_merge", merger.merge)
        graph.add_edge("evidence_collector", "legal_retrieval")
        graph.add_edge("legal_retrieval", "evidence_merge")
        graph.add_edge(
            "evidence_merge",
            "legal_reasoner" if skill_execution is None else "skill_execution",
        )
    if skill_execution is not None:
        graph.add_edge("skill_execution", "legal_reasoner")
    graph.add_edge("legal_reasoner", "verifier")
    graph.add_conditional_edges(
        "verifier",
        route_after_verifier,
        {"retry": "evidence_collector", "end": END},
    )
    return graph.compile()


def route_after_verifier(state: AgentState) -> Literal["retry", "end"]:
    """Only trusted runtime state can choose the retry edge."""

    verification = state["verification"]
    runtime = state["runtime"]
    if verification is None or not verification.requires_more_evidence:
        return "end"
    if state["retry_count"] >= runtime.max_retries:
        return "end"
    if not state["retry_queries"]:
        return "end"
    if state["tool_call_count"] >= runtime.max_tool_calls:
        return "end"
    if len(state["evidence_pool"]) >= runtime.max_evidence:
        return "end"
    return "retry"
