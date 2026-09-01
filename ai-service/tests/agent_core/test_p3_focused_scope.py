from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest
from pydantic import ValidationError

from app.agent_core.errors import AgentReasoningError
from app.agent_core.nodes.legal_reasoner import LegalReasoner
from app.agent_core.nodes.verifier import DeterministicEvidenceGate, SemanticVerifier
from app.agent_core.profiles import COMMERCIAL_LEGAL_REVIEW_PROFILE
from app.agent_core.schemas import (
    AgentPlan,
    AgentProfessionalPolicy,
    AgentReviewExecutionPolicy,
    AgentRuntimeContext,
    CandidateRiskIssue,
    EvidenceEntry,
    ModelCandidateAnalysis,
)
from app.agent_core.state import AgentState, create_agent_state
from app.schemas.evidence import ContractEvidence


class StaticLLM:
    def __init__(self, payload: dict[str, Any]) -> None:
        self.payload = payload
        self.messages: list[str] = []

    async def chat_json(self, message: str, **_: Any) -> str:
        self.messages.append(message)
        return json.dumps(self.payload, ensure_ascii=False)


def _professional_policy() -> AgentProfessionalPolicy:
    return AgentProfessionalPolicy(
        skill_id="service_agreement_review",
        skill_version="v1.0",
        policy_version="1.0",
        review_dimensions=("payment", "intellectual_property", "termination"),
        risk_taxonomy=(
            "PAYMENT_RISK",
            "INTELLECTUAL_PROPERTY_RISK",
            "TERMINATION_RISK",
        ),
        contract_retrieval_scope=(
            "acceptance_payment",
            "indemnity_ip",
            "termination_dispute",
        ),
        legal_retrieval_scope=("civil_code_contract",),
        required_review_topics=("payment", "intellectual_property", "termination"),
        recommendation_policy=("payment_trigger", "breach_termination"),
    )


def _review_policy(
    *,
    mode: str = "clause_focused",
    dimensions: tuple[str, ...] = ("payment", "termination"),
    risks: tuple[str, ...] = ("PAYMENT_RISK", "TERMINATION_RISK"),
) -> AgentReviewExecutionPolicy:
    return AgentReviewExecutionPolicy(
        skill_id="service_agreement_review",
        skill_version="v1.0",
        review_mode=mode,
        review_mode_version="v1.0",
        perspective="neutral",
        effective_review_dimensions=dimensions,
        effective_risk_taxonomy=risks,
        contract_retrieval_scope=("acceptance_payment", "termination_dispute"),
        legal_scope=("civil_code_contract",),
        recommendation_focus=("focus_selected_clauses",),
        authorized_recommendation_policy=("payment_trigger", "breach_termination"),
    )


def _state(
    *,
    candidate: CandidateRiskIssue | None = None,
    review_policy: AgentReviewExecutionPolicy | None = None,
) -> AgentState:
    state = create_agent_state(
        runtime=AgentRuntimeContext(
            run_id="focused-scope-test",
            user_id=1,
            document_id="doc-A",
            skill="commercial-legal.review",
            professional_policy=_professional_policy(),
            review_execution_policy=review_policy or _review_policy(),
        ),
        question="仅审查付款和终止条款",
        skill_profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
    )
    state["plan"] = AgentPlan(
        intent="contract_review",
        party_role=None,
        jurisdiction="中国",
        review_scope=["payment", "termination"],
        assumptions=[],
        missing_context=[],
        steps=[],
    )
    state["evidence_pool"] = [
        EvidenceEntry(
            evidence_id="E1",
            evidence=ContractEvidence(
                document_id="doc-A",
                filename="service.pdf",
                page=1,
                chunk_index=0,
                quote="付款、终止及知识产权条款位于同一段。",
            ),
        )
    ]
    if candidate is not None:
        state["candidate_issues"] = [candidate]
    return state


def _model_issue(category: str) -> dict[str, Any]:
    return {
        "clause": "付款或终止条款",
        "risk": "授权范围内风险",
        "severity": "medium",
        "evidence_ids": ["E1"],
        "suggestion": "修订授权范围内条款",
        "risk_category": category,
        "recommendation_focus": "payment_trigger",
    }


def _candidate(category: str, *, risk: str = "授权范围内风险") -> CandidateRiskIssue:
    return CandidateRiskIssue(
        candidate_id="R1",
        clause="相关条款",
        risk=risk,
        severity="medium",
        evidence_ids=["E1"],
        suggestion="修订相关条款",
        risk_category=category,
        recommendation_focus="payment_trigger",
    )


@pytest.mark.parametrize("category", ("PAYMENT_RISK", "TERMINATION_RISK"))
def test_focused_reasoner_accepts_authorized_primary_risks(category: str) -> None:
    llm = StaticLLM({"issues": [_model_issue(category)]})

    update = asyncio.run(LegalReasoner(llm).reason(_state()))

    assert update["candidate_issues"][0].risk_category == category
    assert "AUTHORIZED PRIMARY RISK DIMENSIONS" in llm.messages[0]


def test_reasoner_schema_bounds_multi_issue_compact_output() -> None:
    issue = {
        **_model_issue("PAYMENT_RISK"),
        "clause": "C" * 80,
        "risk": "R" * 240,
        "suggestion": "S" * 160,
        "requires_legal_evidence": False,
    }
    payload = {"issues": [issue for _ in range(8)]}

    validated = ModelCandidateAnalysis.model_validate(payload)

    assert len(validated.model_dump_json()) <= 8192
    with pytest.raises(ValidationError):
        ModelCandidateAnalysis.model_validate({"issues": [issue for _ in range(9)]})


def test_focused_reasoner_large_input_multiple_issues_completes_compactly() -> None:
    state = _state()
    entry = state["evidence_pool"][0]
    state["evidence_pool"] = [
        entry.model_copy(
            update={
                "evidence": entry.evidence.model_copy(
                    update={"quote": "付款与终止上下文。" * 4000}
                )
            }
        )
    ]
    issues = [
        {
            **_model_issue(
                "PAYMENT_RISK" if index % 2 == 0 else "TERMINATION_RISK"
            ),
            "clause": f"条款 {index + 1}",
            "risk": "简要风险摘要",
            "suggestion": "简要修订建议",
            "requires_legal_evidence": False,
        }
        for index in range(6)
    ]
    llm = StaticLLM({"issues": issues})

    update = asyncio.run(LegalReasoner(llm).reason(state))

    assert len(update["candidate_issues"]) == 6
    assert "最多输出 8 个候选" in llm.messages[0]
    assert "禁止输出思维过程" in llm.messages[0]


def test_focused_reasoner_rejects_other_relevant_scope_bypass() -> None:
    llm = StaticLLM({
        "issues": [{
            **_model_issue("OTHER_RELEVANT_RISK"),
            "clause": "知识产权",
            "risk": "知识产权归属风险",
            "suggestion": "调整知识产权归属",
            "recommendation_focus": "evidence_remediation",
        }]
    })

    with pytest.raises(AgentReasoningError):
        asyncio.run(LegalReasoner(llm).reason(_state()))


@pytest.mark.parametrize("category", ("PAYMENT_RISK", "TERMINATION_RISK"))
def test_focused_gate_accepts_authorized_primary_risks(category: str) -> None:
    issue = _candidate(category)
    result = DeterministicEvidenceGate().check(issue, _state(candidate=issue))

    assert result.rejection is None
    assert result.candidate == issue


def test_focused_gate_rejects_unrelated_primary_ip_risk() -> None:
    issue = _candidate(
        "INTELLECTUAL_PROPERTY_RISK",
        risk="独立的知识产权归属风险",
    )
    result = DeterministicEvidenceGate().check(issue, _state(candidate=issue))

    assert result.candidate is None
    assert result.rejection is not None
    assert result.rejection.reason_code == "candidate_outside_focused_scope"


def test_focused_gate_rejects_primary_sla_risk() -> None:
    issue = _candidate("SLA_RISK", risk="独立的服务水平风险")
    result = DeterministicEvidenceGate().check(issue, _state(candidate=issue))

    assert result.candidate is None
    assert result.rejection is not None
    assert result.rejection.reason_code == "candidate_outside_focused_scope"


def test_focused_verifier_prevents_unrelated_standalone_ip_acceptance() -> None:
    issue = _candidate(
        "INTELLECTUAL_PROPERTY_RISK",
        risk="独立的知识产权归属风险",
    )
    llm = StaticLLM({
        "candidate_id": "R1",
        "status": "supported",
        "supported_evidence_ids": ["E1"],
        "reason_code": "semantic_supported",
        "retry_queries": [],
    })

    update = asyncio.run(SemanticVerifier(llm).verify(_state(candidate=issue)))

    assert llm.messages == []
    assert update["verification"].unsupported_count == 1
    assert update["verification"].issues[0].reason_code == "candidate_outside_focused_scope"
    assert update["final_result"].issues == []


def test_comprehensive_service_still_allows_primary_ip_risk() -> None:
    policy = _review_policy(
        mode="comprehensive",
        dimensions=("payment", "intellectual_property", "termination"),
        risks=("PAYMENT_RISK", "INTELLECTUAL_PROPERTY_RISK", "TERMINATION_RISK"),
    )
    issue = _candidate("INTELLECTUAL_PROPERTY_RISK")
    result = DeterministicEvidenceGate().check(
        issue,
        _state(candidate=issue, review_policy=policy),
    )

    assert result.rejection is None


@pytest.mark.parametrize("mode", ("party_a", "party_b"))
def test_party_modes_remain_outside_focused_scope_gate(mode: str) -> None:
    policy = _review_policy(
        mode=mode,
        dimensions=("payment", "intellectual_property", "termination"),
        risks=("PAYMENT_RISK", "INTELLECTUAL_PROPERTY_RISK", "TERMINATION_RISK"),
    )
    issue = _candidate("INTELLECTUAL_PROPERTY_RISK")
    result = DeterministicEvidenceGate().check(
        issue,
        _state(candidate=issue, review_policy=policy),
    )

    assert result.rejection is None


def test_comprehensive_nda_style_risk_remains_outside_focused_scope_gate() -> None:
    policy = _review_policy(
        mode="comprehensive",
        dimensions=("intellectual_property",),
        risks=("INTELLECTUAL_PROPERTY_RISK",),
    )
    issue = _candidate("INTELLECTUAL_PROPERTY_RISK")
    result = DeterministicEvidenceGate().check(
        issue,
        _state(candidate=issue, review_policy=policy),
    )

    assert result.rejection is None
