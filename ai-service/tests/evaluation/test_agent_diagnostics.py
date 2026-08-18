from __future__ import annotations

import unittest
from typing import Any

from app.agent_core.schemas import (
    AgentPlan,
    CandidateRiskIssue,
    EvidenceEntry,
    IssueVerification,
    VerificationResult,
    VerifiedAgentResult,
)
from app.evaluation.agent_diagnostics import (
    AgentDiagnosticRunner,
    DiagnosticScopeError,
    FailureStage,
    PaymentDiagnosticSignals,
    build_collector_diagnostic,
    build_planner_diagnostic,
    build_reasoner_diagnostic,
    build_verifier_diagnostic,
    classify_payment_failure,
    payment_gold_risk,
    validate_diagnostic_scope,
)
from tests.evaluation.helpers import case, evidence


def signals(**overrides: bool | None) -> PaymentDiagnosticSignals:
    values: dict[str, bool | None] = {
        "planner_payment_covered": None,
        "collector_payment_evidence_found": None,
        "reasoner_payment_candidate_found": None,
        "reasoner_payment_candidate_uses_gold_evidence": None,
        "verifier_payment_supported": None,
        "final_verified_payment_issue_found": None,
        "final_report_payment_issue_found": None,
    }
    values.update(overrides)
    return PaymentDiagnosticSignals.model_validate(values)


def payment_plan() -> AgentPlan:
    return AgentPlan.model_validate(
        {
            "intent": "contract_review",
            "party_role": None,
            "jurisdiction": "中国",
            "review_scope": ["payment"],
            "assumptions": ["中立审查"],
            "missing_context": ["party_role"],
            "steps": [
                {
                    "tool": "contract_evidence_search",
                    "purpose": "检索付款与发票条款",
                    "query": "付款期限 九十日",
                    "top_k": 5,
                }
            ],
        }
    )


def payment_candidate(evidence_ids: list[str] | None = None) -> CandidateRiskIssue:
    return CandidateRiskIssue(
        candidate_id="R1",
        clause="付款条款",
        risk="九十日付款期限可能影响现金流",
        severity="medium",
        evidence_ids=evidence_ids if evidence_ids is not None else ["E1"],
        suggestion="建议缩短付款期限",
    )


class FailureClassificationTests(unittest.TestCase):
    def test_planner_miss(self) -> None:
        value = signals(
            planner_payment_covered=False,
            collector_payment_evidence_found=False,
            reasoner_payment_candidate_found=False,
            final_verified_payment_issue_found=False,
            final_report_payment_issue_found=False,
        )
        self.assertEqual(classify_payment_failure(value), FailureStage.PLANNER_MISS)

    def test_collector_miss(self) -> None:
        value = signals(
            planner_payment_covered=True,
            collector_payment_evidence_found=False,
            reasoner_payment_candidate_found=False,
            final_verified_payment_issue_found=False,
            final_report_payment_issue_found=False,
        )
        self.assertEqual(classify_payment_failure(value), FailureStage.COLLECTOR_MISS)

    def test_reasoner_miss(self) -> None:
        value = signals(
            planner_payment_covered=True,
            collector_payment_evidence_found=True,
            reasoner_payment_candidate_found=False,
            final_verified_payment_issue_found=False,
            final_report_payment_issue_found=False,
        )
        self.assertEqual(classify_payment_failure(value), FailureStage.REASONER_MISS)

    def test_reasoner_evidence_misbind(self) -> None:
        value = signals(
            collector_payment_evidence_found=True,
            reasoner_payment_candidate_found=True,
            reasoner_payment_candidate_uses_gold_evidence=False,
            final_verified_payment_issue_found=False,
            final_report_payment_issue_found=False,
        )
        self.assertEqual(
            classify_payment_failure(value), FailureStage.REASONER_EVIDENCE_MISBIND
        )

    def test_verifier_reject(self) -> None:
        value = signals(
            collector_payment_evidence_found=True,
            reasoner_payment_candidate_found=True,
            reasoner_payment_candidate_uses_gold_evidence=True,
            verifier_payment_supported=False,
            final_verified_payment_issue_found=False,
            final_report_payment_issue_found=False,
        )
        self.assertEqual(classify_payment_failure(value), FailureStage.VERIFIER_REJECT)

    def test_adapter_loss(self) -> None:
        value = signals(
            final_verified_payment_issue_found=True,
            final_report_payment_issue_found=False,
        )
        self.assertEqual(classify_payment_failure(value), FailureStage.ADAPTER_LOSS)

    def test_no_failure(self) -> None:
        value = signals(
            final_verified_payment_issue_found=True,
            final_report_payment_issue_found=True,
        )
        self.assertEqual(classify_payment_failure(value), FailureStage.NO_FAILURE)

    def test_unknown_is_conservative(self) -> None:
        self.assertEqual(classify_payment_failure(signals()), FailureStage.UNKNOWN)


class DiagnosticExtractionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.eval_case = case()
        self.gold = payment_gold_risk(self.eval_case)
        self.entry = EvidenceEntry(evidence_id="E1", evidence=evidence())

    def test_planner_payment_coverage_is_deterministic(self) -> None:
        diagnostic = build_planner_diagnostic(payment_plan())
        self.assertTrue(diagnostic.payment_covered)
        self.assertEqual(diagnostic.initial_search_queries, ["付款期限 九十日"])
        self.assertIn("付款", diagnostic.relevant_terms)

    def test_collector_reuses_exact_gold_evidence_match(self) -> None:
        diagnostic = build_collector_diagnostic([self.entry], self.gold, retry_count=0)
        self.assertTrue(diagnostic.payment_evidence_found)
        self.assertEqual(diagnostic.payment_evidence_ids, ["E1"])
        self.assertEqual(diagnostic.payment_evidence_match_kinds["E1"], "exact")
        self.assertTrue(diagnostic.payment_found_initial)
        self.assertFalse(diagnostic.payment_found_after_retry)

    def test_retry_round_is_unknown_when_final_pool_has_payment(self) -> None:
        diagnostic = build_collector_diagnostic([self.entry], self.gold, retry_count=1)
        self.assertIsNone(diagnostic.payment_found_initial)
        self.assertIsNone(diagnostic.payment_found_after_retry)

    def test_reasoner_payment_candidate_and_gold_binding(self) -> None:
        diagnostic = build_reasoner_diagnostic(
            [payment_candidate()], self.gold, ["E1"]
        )
        self.assertTrue(diagnostic.payment_candidate_found)
        self.assertTrue(diagnostic.payment_candidate_uses_gold_evidence)
        self.assertEqual(diagnostic.payment_candidate_ids, ["R1"])

    def test_verifier_distinguishes_deterministic_rejection(self) -> None:
        decision = IssueVerification(
            candidate_id="R1",
            status="unsupported",
            supported_evidence_ids=[],
            reason_code="candidate_evidence_id_not_found",
            retry_queries=[],
        )
        diagnostic = build_verifier_diagnostic(
            ["R1"], [decision], final_retry_queries=[]
        )
        self.assertEqual(
            diagnostic.payment_candidates[0].deterministic_gate_status,
            "rejected",
        )
        self.assertIsNone(diagnostic.payment_candidates[0].semantic_status)

    def test_semantic_evidence_reason_is_not_a_deterministic_rejection(self) -> None:
        decision = IssueVerification(
            candidate_id="R1",
            status="supported",
            supported_evidence_ids=["E1"],
            reason_code="evidence_directly_supports",
            retry_queries=[],
        )
        diagnostic = build_verifier_diagnostic(
            ["R1"], [decision], final_retry_queries=[]
        )
        self.assertEqual(
            diagnostic.payment_candidates[0].deterministic_gate_status,
            "passed",
        )
        self.assertEqual(
            diagnostic.payment_candidates[0].semantic_status,
            "supported",
        )

    def test_scope_validation_rejects_other_document_evidence(self) -> None:
        wrong = EvidenceEntry(
            evidence_id="E1",
            evidence=evidence(document_id="other-document"),
        )
        state = {
            "runtime": _runtime_from_case(self.eval_case),
            "evidence_pool": [wrong],
        }
        with self.assertRaisesRegex(DiagnosticScopeError, "document scope"):
            validate_diagnostic_scope(self.eval_case, state)


class FakeDiagnosticGraph:
    async def ainvoke(self, input: dict[str, Any]) -> dict[str, Any]:
        return {
            **input,
            "plan": payment_plan(),
            "evidence_pool": [EvidenceEntry(evidence_id="E1", evidence=evidence())],
            "candidate_issues": [],
            "verification": VerificationResult(
                issues=[],
                requires_more_evidence=False,
                retry_queries=[],
                supported_count=0,
                unsupported_count=0,
                needs_more_evidence_count=0,
            ),
            "final_result": VerifiedAgentResult(summary="未发现风险", issues=[]),
        }


class DiagnosticRunnerTests(unittest.IsolatedAsyncioTestCase):
    async def test_runner_binds_case_scope_and_reads_real_state_shape(self) -> None:
        result = await AgentDiagnosticRunner(FakeDiagnosticGraph()).run(case())
        self.assertEqual(result.document_id, "doc-gold")
        self.assertEqual(result.collector.payment_evidence_ids, ["E1"])
        self.assertEqual(result.payment_failure_stage, FailureStage.REASONER_MISS)
        self.assertEqual(result.tool_argument_observability, "plan_initial_queries_only")


def _runtime_from_case(eval_case):
    from app.agent_core.schemas import AgentRuntimeContext

    return AgentRuntimeContext(
        run_id="scope-test",
        user_id=eval_case.user_id,
        document_id=eval_case.document.document_id,
        skill=eval_case.skill,
    )


if __name__ == "__main__":
    unittest.main()
