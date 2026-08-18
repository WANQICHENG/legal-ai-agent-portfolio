"""Independent bounded LangGraph for Agent Core v2 Phase 1B tests."""

from __future__ import annotations

from typing import Any, Literal

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from app.agent_core.nodes.evidence_collector import EvidenceCollector
from app.agent_core.nodes.legal_reasoner import LegalReasoner
from app.agent_core.nodes.planner import Planner
from app.agent_core.nodes.verifier import SemanticVerifier
from app.agent_core.state import AgentState
from app.agent_core.tracing import NodeTrace, elapsed_ms, trace_started


def build_agent_core_graph(
    *,
    planner: Planner,
    evidence_collector: EvidenceCollector,
    legal_reasoner: LegalReasoner,
    verifier: SemanticVerifier,
) -> CompiledStateGraph:
    """Compile the four-node graph without connecting it to any FastAPI route."""

    async def planner_node(state: AgentState) -> dict[str, Any]:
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

    graph = StateGraph(AgentState)
    graph.add_node("planner", planner_node)
    graph.add_node("evidence_collector", evidence_collector.collect)
    graph.add_node("legal_reasoner", legal_reasoner.reason)
    graph.add_node("verifier", verifier.verify)
    graph.add_edge(START, "planner")
    graph.add_edge("planner", "evidence_collector")
    graph.add_edge("evidence_collector", "legal_reasoner")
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
