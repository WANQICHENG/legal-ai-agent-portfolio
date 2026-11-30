from __future__ import annotations

import unittest

from app.agent_core.errors import AgentReportAdapterError
from app.agent_core.report_adapter import AgentReportAdapter
from app.agent_core.schemas import (
    RiskEvidenceBinding,
    VerifiedAgentResult,
    VerifiedRiskIssue,
)
from app.schemas.evidence import ContractEvidence


def evidence(
    *,
    document_id: str = "doc-A",
    filename: str = "gold.pdf",
    page: int | None = 4,
    chunk_index: int = 3,
    quote: str = "双方未约定赔偿责任上限。",
) -> ContractEvidence:
    return ContractEvidence(
        document_id=document_id,
        filename=filename,
        page=page,
        chunk_index=chunk_index,
        quote=quote,
    )


def issue(
    candidate_id: str,
    severity: str,
    bound_evidence: list[ContractEvidence],
) -> VerifiedRiskIssue:
    return VerifiedRiskIssue(
        candidate_id=candidate_id,
        clause="违约责任",
        risk=f"经验证风险 {candidate_id}",
        severity=severity,
        evidence_ids=[f"E{index}" for index in range(1, len(bound_evidence) + 1)],
        evidence=bound_evidence,
        evidence_binding=RiskEvidenceBinding(
            contract_citations=[
                f"E{index}" for index in range(1, len(bound_evidence) + 1)
            ],
        ),
        suggestion=f"修改建议 {candidate_id}",
    )


class AgentReportAdapterTest(unittest.TestCase):
    def setUp(self) -> None:
        self.adapter = AgentReportAdapter()

    def test_single_issue_preserves_exact_contract_evidence_and_source(self) -> None:
        original = evidence()
        result = VerifiedAgentResult(
            summary="识别到一项经证据验证的风险。",
            issues=[issue("R1", "high", [original])],
        )

        report = self.adapter.from_verified(result, expected_document_id="doc-A")

        bound = report.issues[0].evidence[0]
        self.assertEqual(bound, original)
        self.assertEqual(bound.page, 4)
        self.assertEqual(bound.quote, "双方未约定赔偿责任上限。")
        self.assertEqual(
            report.sources,
            [
                {
                    "type": "contract",
                    "document_id": "doc-A",
                    "filename": "gold.pdf",
                    "page": 4,
                    "chunk_index": 3,
                }
            ],
        )

    def test_multiple_issues_use_highest_verified_severity(self) -> None:
        result = VerifiedAgentResult(
            summary="多项风险。",
            issues=[
                issue("R1", "medium", [evidence(page=2, chunk_index=1)]),
                issue("R2", "critical", [evidence(page=4, chunk_index=3)]),
                issue("R3", "low", [evidence(page=3, chunk_index=2)]),
            ],
        )

        report = self.adapter.from_verified(result, expected_document_id="doc-A")

        self.assertEqual(report.risk_level, "critical")
        self.assertEqual(len(report.issues), 3)
        self.assertEqual(len(report.recommendations), 3)

    def test_multiple_evidence_sources_remain_distinct_and_ordered(self) -> None:
        first = evidence(page=2, chunk_index=1, quote="付款期限为九十日。")
        second = evidence(page=3, chunk_index=2, quote="合同自动续期一年。")
        result = VerifiedAgentResult(
            summary="多证据风险。",
            issues=[issue("R1", "high", [first, second])],
        )

        report = self.adapter.from_verified(result, expected_document_id="doc-A")

        self.assertEqual(report.issues[0].evidence, [first, second])
        self.assertEqual(
            [(source["page"], source["chunk_index"]) for source in report.sources],
            [(2, 1), (3, 2)],
        )

    def test_empty_verified_result_maps_to_cautious_valid_report(self) -> None:
        report = self.adapter.from_verified(
            VerifiedAgentResult(summary="", issues=[]),
            expected_document_id="doc-A",
        )

        self.assertEqual(report.risk_level, "unknown")
        self.assertEqual(report.issues, [])
        self.assertEqual(report.sources, [])
        self.assertIn("未发现经验证支持", report.summary)
        self.assertIn("不代表合同不存在其他风险", report.summary)

    def test_cross_document_evidence_fails_closed(self) -> None:
        result = VerifiedAgentResult(
            summary="风险。",
            issues=[issue("R1", "high", [evidence(document_id="doc-B")])],
        )

        with self.assertRaisesRegex(
            AgentReportAdapterError,
            "outside document scope",
        ):
            self.adapter.from_verified(result, expected_document_id="doc-A")

    def test_empty_internal_evidence_fails_closed(self) -> None:
        unsafe_issue = VerifiedRiskIssue.model_construct(
            candidate_id="R1",
            clause="条款",
            risk="风险",
            severity="high",
            evidence_ids=[],
            evidence=[],
            suggestion="建议",
        )
        unsafe_result = VerifiedAgentResult.model_construct(
            summary="unsafe",
            issues=[unsafe_issue],
        )

        with self.assertRaisesRegex(AgentReportAdapterError, "no contract evidence"):
            self.adapter.from_verified(
                unsafe_result,
                expected_document_id="doc-A",
            )


if __name__ == "__main__":
    unittest.main()
