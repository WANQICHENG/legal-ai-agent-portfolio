import unittest

from app.evaluation.evaluator import AgentEvaluator
from tests.evaluation.helpers import (
    case,
    evidence,
    gold_evidence,
    gold_risk,
    issue,
    report,
)


class AgentEvaluatorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.evaluator = AgentEvaluator()

    def test_matched_report_has_full_core_metrics(self) -> None:
        result = self.evaluator.evaluate(case(), report([issue()]))

        self.assertEqual(result.risk_recall, 1.0)
        self.assertEqual(result.gold_citation_accuracy, 1.0)
        self.assertEqual(result.gold_citation_precision, 1.0)
        self.assertEqual(result.citation_integrity_precision, 1.0)
        self.assertEqual(result.unsupported_claim_rate, 0.0)

    def test_duplicate_agent_risk_is_unsupported_not_extra_recall(self) -> None:
        result = self.evaluator.evaluate(case(), report([issue(), issue()]))

        self.assertEqual(result.matched_risk_count, 1)
        self.assertEqual(result.risk_recall, 1.0)
        self.assertEqual(result.unsupported_issue_count, 1)
        self.assertEqual(result.unsupported_claim_rate, 0.5)

    def test_wrong_extra_document_separates_gold_and_integrity_failure(self) -> None:
        actual = issue(citations=[evidence(), evidence(document_id="other")])
        result = self.evaluator.evaluate(case(), report([actual]))

        self.assertEqual(result.matched_risk_count, 1)
        self.assertEqual(result.gold_aligned_issue_count, 0)
        self.assertEqual(result.gold_aligned_citation_count, 1)
        self.assertEqual(result.gold_citation_precision, 0.5)
        self.assertEqual(result.citation_integrity_precision, 0.5)

    def test_known_hallucination_is_explicitly_counted(self) -> None:
        actual = issue(risk="合同约定五亿元违约金")
        result = self.evaluator.evaluate(
            case(forbidden_claims=["五亿元违约金"]), report([actual])
        )

        self.assertEqual(result.known_hallucination_count, 1)
        self.assertEqual(result.known_hallucination_issues, [0])

    def test_empty_agent_result_uses_safe_denominators(self) -> None:
        result = self.evaluator.evaluate(case(), report([]))

        self.assertEqual(result.risk_recall, 0.0)
        self.assertIsNone(result.gold_citation_accuracy)
        self.assertIsNone(result.gold_citation_precision)
        self.assertIsNone(result.citation_integrity_precision)
        self.assertIsNone(result.unsupported_claim_rate)

    def test_no_gold_risk_does_not_report_perfect_recall(self) -> None:
        result = self.evaluator.evaluate(case(expected_risks=[]), report([]))
        self.assertIsNone(result.risk_recall)

    def test_normalized_quote_counts_as_gold_aligned_citation(self) -> None:
        actual = issue(citations=[evidence("付款期限 \n 为九十日。")])
        expected = gold_risk(expected=gold_evidence("付款期限为九十日。"))
        result = self.evaluator.evaluate(
            case(expected_risks=[expected]), report([actual])
        )
        self.assertEqual(result.gold_citation_accuracy, 1.0)


if __name__ == "__main__":
    unittest.main()
