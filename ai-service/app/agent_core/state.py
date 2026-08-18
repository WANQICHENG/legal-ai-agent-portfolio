"""Minimal shared state shape for the bounded Agent Core graph."""

from __future__ import annotations

from typing import TypedDict

from app.agent_core.schemas import (
    AgentPlan,
    AgentRuntimeContext,
    AgentSkillProfile,
    CandidateRiskIssue,
    EvidenceEntry,
    VerificationResult,
    VerifiedAgentResult,
)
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
    tool_call_count: int
    candidate_issues: list[CandidateRiskIssue]
    verification: VerificationResult | None
    verified_issue_ids: list[str]
    final_result: VerifiedAgentResult | None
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
        tool_call_count=0,
        candidate_issues=[],
        verification=None,
        verified_issue_ids=[],
        final_result=None,
        node_trace=[],
        tool_trace=[],
    )
