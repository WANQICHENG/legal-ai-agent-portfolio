from __future__ import annotations

import unittest
from typing import Any

from app.agent_core.errors import AgentSkillIntegrationError
from app.agent_core.graph import build_agent_core_graph
from app.agent_core.nodes.skill_execution import SkillExecutionNode
from app.agent_core.nodes.skill_selection import SkillSelectionNode
from app.agent_core.profiles import COMMERCIAL_LEGAL_REVIEW_PROFILE
from app.agent_core.schemas import (
    AgentPlan,
    AgentRuntimeContext,
    EvidenceEntry,
    LegalEvidence,
    LegalEvidenceEntry,
    VerificationResult,
    VerifiedAgentResult,
)
from app.agent_core.skill_risk_adapter import SkillRiskEvaluationAdapter
from app.agent_core.state import AgentState, create_agent_state
from app.schemas.evidence import ContractEvidence
from legal_skills.models import SkillResult, SkillRiskItem
from legal_skills.service import build_default_execution_service


def contract_entry(quote: str = "甲方应当在收到发票后九十日内付款。") -> EvidenceEntry:
    return EvidenceEntry(
        evidence_id="E1",
        evidence=ContractEvidence(
            document_id="doc-A",
            filename="contract.pdf",
            page=2,
            chunk_index=1,
            quote=quote,
        ),
    )


def legal_entry() -> LegalEvidenceEntry:
    return LegalEvidenceEntry(
        evidence_id="L1",
        evidence=LegalEvidence(
            article_id="civil-code-509",
            law_name="中华人民共和国民法典",
            article_number="第五百零九条",
            content="当事人应当按照约定全面履行自己的义务。",
            category="contract",
            status="active",
            effective_date="2021-01-01",
            source="sample-source",
            score=0.9,
        ),
    )


def state_for(question: str, scope: str) -> AgentState:
    state = create_agent_state(
        runtime=AgentRuntimeContext(
            run_id="skill-run",
            user_id=1,
            document_id="doc-A",
            skill="commercial-legal.review",
        ),
        question=question,
        skill_profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
    )
    state["plan"] = AgentPlan(
        intent="contract_review",
        party_role=None,
        jurisdiction="中国",
        review_scope=[scope],
        assumptions=[],
        missing_context=[],
        steps=[],
    )
    return state


class StubPlanner:
    async def plan(self, **_: Any) -> AgentPlan:
        return AgentPlan(
            intent="contract_review",
            party_role=None,
            jurisdiction="中国",
            review_scope=["payment"],
            assumptions=[],
            missing_context=[],
            steps=[],
        )


class StubCollector:
    async def collect(self, state: AgentState) -> dict[str, Any]:
        evidence = [contract_entry()]
        return {
            "evidence_pool": evidence,
            "contract_evidence": evidence,
            "node_trace": state["node_trace"],
        }


class CapturingReasoner:
    def __init__(self) -> None:
        self.skill_result: SkillResult | None = None

    async def reason(self, state: AgentState) -> dict[str, Any]:
        self.skill_result = state["skill_result"]
        return {
            "candidate_issues": [],
            "node_trace": state["node_trace"],
        }


class StubVerifier:
    async def verify(self, state: AgentState) -> dict[str, Any]:
        return {
            "verification": VerificationResult(
                issues=[],
                requires_more_evidence=False,
                retry_queries=[],
                supported_count=0,
                unsupported_count=0,
                needs_more_evidence_count=0,
            ),
            "retry_queries": [],
            "verified_issue_ids": [],
            "final_result": VerifiedAgentResult(summary="无风险", issues=[]),
            "node_trace": state["node_trace"],
        }


class SkillAgentIntegrationTest(unittest.IsolatedAsyncioTestCase):
    def test_agent_state_has_internal_skill_defaults(self) -> None:
        state = state_for("分析合同", "other")

        self.assertIsNone(state["selected_skill"])
        self.assertIsNone(state["skill_result"])
        self.assertEqual(state["skill_evaluated_issues"], [])

    async def test_payment_skill_selection(self) -> None:
        result = await SkillSelectionNode().select(
            state_for("请分析付款期限风险", "liability")
        )
        self.assertEqual(result["selected_skill"], "payment_review")

    async def test_renewal_skill_selection(self) -> None:
        result = await SkillSelectionNode().select(
            state_for("请分析自动续期条款", "payment")
        )
        self.assertEqual(result["selected_skill"], "renewal_review")

    async def test_breach_skill_selection(self) -> None:
        result = await SkillSelectionNode().select(
            state_for("请分析违约责任风险", "payment")
        )
        self.assertEqual(result["selected_skill"], "breach_review")

    def test_skill_result_adapter_binds_trusted_contract_evidence(self) -> None:
        result = SkillResult(
            skill_id="payment_review",
            risk_items=(
                SkillRiskItem(
                    risk_category="payment_delay",
                    description="发现付款期限相关证据。",
                    evidence_ids=("E1",),
                ),
            ),
            required_evidence=("contract_clause",),
            confidence=1.0,
            status="completed",
        )

        issues = SkillRiskEvaluationAdapter().adapt(
            result,
            contract_evidence=[contract_entry()],
            legal_evidence=[],
            expected_document_id="doc-A",
        )

        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0].evidence_ids, ["E1"])
        self.assertEqual(
            issues[0].evidence_binding.contract_citations,
            ["E1"],
        )
        self.assertEqual(issues[0].evidence[0].page, 2)

    def test_adapter_accepts_trusted_legal_only_binding(self) -> None:
        result = SkillResult(
            skill_id="breach_review",
            risk_items=(
                SkillRiskItem(
                    risk_category="breach_responsibility",
                    description="发现法律责任依据。",
                    evidence_ids=("L1",),
                ),
            ),
            required_evidence=("legal_article",),
            confidence=1.0,
            status="completed",
        )

        issues = SkillRiskEvaluationAdapter().adapt(
            result,
            contract_evidence=[],
            legal_evidence=[legal_entry()],
            expected_document_id="doc-A",
        )

        self.assertEqual(issues[0].evidence, [])
        self.assertEqual(issues[0].evidence_binding.legal_citations, ["L1"])
        self.assertEqual(issues[0].legal_citations[0].evidence_id, "L1")

    def test_evidence_binding_failure_rejects_unknown_id(self) -> None:
        result = SkillResult(
            skill_id="payment_review",
            risk_items=(
                SkillRiskItem(
                    risk_category="payment_delay",
                    description="发现付款期限相关证据。",
                    evidence_ids=("E999",),
                ),
            ),
            required_evidence=("contract_clause",),
            confidence=1.0,
            status="completed",
        )

        with self.assertRaisesRegex(
            AgentSkillIntegrationError,
            "outside Agent State",
        ):
            SkillRiskEvaluationAdapter().adapt(
                result,
                contract_evidence=[contract_entry()],
                legal_evidence=[],
                expected_document_id="doc-A",
            )

    async def test_unknown_skill_is_rejected(self) -> None:
        state = state_for("分析合同", "other")
        state["selected_skill"] = "unknown_review"
        state["evidence_pool"] = [contract_entry()]

        with self.assertRaisesRegex(
            AgentSkillIntegrationError,
            "execution failed",
        ):
            await SkillExecutionNode(
                build_default_execution_service()
            ).execute(state)

    async def test_graph_places_skill_execution_before_reasoner(self) -> None:
        reasoner = CapturingReasoner()
        graph = build_agent_core_graph(
            planner=StubPlanner(),  # type: ignore[arg-type]
            evidence_collector=StubCollector(),  # type: ignore[arg-type]
            legal_reasoner=reasoner,  # type: ignore[arg-type]
            verifier=StubVerifier(),  # type: ignore[arg-type]
            skill_selection=SkillSelectionNode(),
            skill_execution=SkillExecutionNode(
                build_default_execution_service()
            ),
        )

        result = await graph.ainvoke(
            state_for("请分析付款期限风险", "payment")
        )

        self.assertEqual(result["selected_skill"], "payment_review")
        self.assertIsNotNone(reasoner.skill_result)
        assert reasoner.skill_result is not None
        self.assertEqual(reasoner.skill_result.skill_id, "payment_review")
        self.assertGreaterEqual(len(result["skill_evaluated_issues"]), 1)


if __name__ == "__main__":
    unittest.main()
