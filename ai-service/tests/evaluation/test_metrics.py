import unittest

from app.evaluation.metrics import aggregate_macro, aggregate_micro, safe_ratio
from app.evaluation.schemas import EvalCaseResult


def result(**overrides: object) -> EvalCaseResult:
    values: dict[str, object] = {
        "case_id": "case",
        "actual_report": {
            "summary": "测试报告",
            "risk_level": "unknown",
            "issues": [],
            "recommendations": ["律师复核"],
            "sources": [],
        },
        "gold_risk_count": 4,
        "actual_risk_count": 5,
        "matched_risk_count": 3,
        "risk_recall": 0.75,
        "actual_issue_with_citation_count": 4,
        "gold_aligned_issue_count": 3,
        "gold_citation_accuracy": 0.75,
        "citation_count": 5,
        "gold_aligned_citation_count": 4,
        "gold_citation_precision": 0.8,
        "citation_integrity_valid_count": 5,
        "citation_integrity_precision": 1.0,
        "citation_integrity_failures": [],
        "unsupported_issue_count": 1,
        "unsupported_claim_rate": 0.2,
        "known_hallucination_count": 0,
        "latency_ms": 10,
        "retry_count": 0,
        "tool_call_count": 1,
        "matches": [],
        "missed_gold_risks": [],
        "unsupported_actual_issues": [4],
        "known_hallucination_issues": [],
    }
    values.update(overrides)
    return EvalCaseResult.model_validate(values)


class MetricsTests(unittest.TestCase):
    def test_risk_recall_arithmetic(self) -> None:
        self.assertEqual(safe_ratio(3, 4), 0.75)

    def test_gold_citation_accuracy_and_precision_arithmetic(self) -> None:
        self.assertEqual(safe_ratio(3, 4), 0.75)
        self.assertEqual(safe_ratio(4, 5), 0.8)

    def test_unsupported_rate_arithmetic(self) -> None:
        self.assertEqual(safe_ratio(1, 5), 0.2)

    def test_zero_denominator_is_none(self) -> None:
        self.assertIsNone(safe_ratio(0, 0))

    def test_micro_uses_pooled_counts(self) -> None:
        micro = aggregate_micro([result(), result(case_id="case-2")])
        self.assertEqual(micro.risk_recall, 0.75)
        self.assertEqual(micro.gold_citation_precision, 0.8)
        self.assertEqual(micro.citation_integrity_precision, 1.0)
        self.assertEqual(micro.unsupported_claim_rate, 0.2)

    def test_macro_ignores_undefined_case_metric(self) -> None:
        macro = aggregate_macro(
            [
                result(),
                result(
                    case_id="empty",
                    risk_recall=None,
                    gold_citation_accuracy=None,
                    citation_integrity_precision=None,
                ),
            ]
        )
        self.assertEqual(macro.risk_recall, 0.75)
        self.assertEqual(macro.gold_citation_accuracy, 0.75)
        self.assertEqual(macro.citation_integrity_precision, 1.0)


if __name__ == "__main__":
    unittest.main()
