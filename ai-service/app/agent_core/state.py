"""Minimal shared state shape for future Agent Core graph nodes."""

from __future__ import annotations

from typing import TypedDict

from app.agent_core.schemas import AgentPlan, AgentRuntimeContext, AgentSkillProfile, EvidenceEntry
from app.agent_core.tracing import NodeTrace, ToolTrace


class AgentState(TypedDict):
    runtime: AgentRuntimeContext
    question: str
    skill_profile: AgentSkillProfile
    plan: AgentPlan | None
    evidence_pool: list[EvidenceEntry]
    next_evidence_seq: int
    retry_count: int
    retry_queries: list[str]
    node_trace: list[NodeTrace]
    tool_trace: list[ToolTrace]


def create_agent_state(
    *,
    runtime: AgentRuntimeContext,
    question: str,
    skill_profile: AgentSkillProfile,
) -> AgentState:
    normalized_question = question.strip()
    if not normalized_question:
        raise ValueError("question must not be blank")
    return AgentState(
        runtime=runtime,
        question=normalized_question,
        skill_profile=skill_profile,
        plan=None,
        evidence_pool=[],
        next_evidence_seq=1,
        retry_count=0,
        retry_queries=[],
        node_trace=[],
        tool_trace=[],
    )
