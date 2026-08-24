"""Minimal shared state shape for the bounded Agent Core graph."""

from __future__ import annotations

from typing import TypedDict

from app.agent_core.schemas import (
    AgentPlan,
    AgentRuntimeContext,
    AgentSkillProfile,
    CandidateRiskIssue,
    EvidenceEntry,
    LegalEvidenceEntry,
    UnifiedEvidence,
    VerificationResult,
    VerifiedAgentResult,
    VerifiedRiskIssue,
)
from app.agent_core.tracing import NodeTrace, ToolTrace
from legal_skills.models import SkillResult


class AgentState(TypedDict):
    runtime: AgentRuntimeContext
    question: str
    skill_profile: AgentSkillProfile
    plan: AgentPlan | None
    selected_skill: str | None
    skill_result: SkillResult | None
    skill_evaluated_issues: list[VerifiedRiskIssue]
    evidence_pool: list[EvidenceEntry]
    contract_evidence: list[EvidenceEntry]
    legal_evidence: list[LegalEvidenceEntry]
    merged_evidence: list[UnifiedEvidence]
    legal_retrieval_attempted: bool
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
        selected_skill=None,
        skill_result=None,
        skill_evaluated_issues=[],
        evidence_pool=[],
        contract_evidence=[],
        legal_evidence=[],
        merged_evidence=[],
        legal_retrieval_attempted=False,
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
