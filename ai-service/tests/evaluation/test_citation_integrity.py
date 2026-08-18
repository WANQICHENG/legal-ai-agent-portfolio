import unittest

from app.evaluation.evaluator import AgentEvaluator
from app.schemas.evidence import ContractEvidence
from tests.evaluation.helpers import case, evidence, issue, report


class CitationIntegrityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.evaluator = AgentEvaluator()

    def test_unmatched_risk_with_valid_scoped_evidence_has_integrity(self) -> None:
        unexpected = issue(clause="服务内容", risk="服务范围约定不明确")
        result = self.evaluator.evaluate(case(), report([unexpected]))

        self.assertEqual(result.gold_citation_accuracy, 0.0)
        self.assertEqual(result.gold_citation_precision, 0.0)
        self.assertEqual(result.citation_integrity_precision, 1.0)
        self.assertEqual(result.unsupported_actual_issues, [0])
        self.assertEqual(result.citation_integrity_failures, [])

    def test_wrong_document_fails_integrity(self) -> None:
        result = self._evaluate(evidence(document_id="other-document"))
        self.assertEqual(result.citation_integrity_precision, 0.0)
        self.assertEqual(result.citation_integrity_failures[0].reasons, ["wrong_document"])

    def test_blank_quote_fails_integrity(self) -> None:
        result = self._evaluate(evidence("   "))
        self.assertEqual(result.citation_integrity_precision, 0.0)
        self.assertEqual(result.citation_integrity_failures[0].reasons, ["blank_quote"])

    def test_blank_filename_fails_integrity(self) -> None:
        actual_evidence = evidence().model_copy(update={"filename": "  "})
        result = self._evaluate(actual_evidence)
        self.assertEqual(result.citation_integrity_precision, 0.0)
        self.assertEqual(result.citation_integrity_failures[0].reasons, ["blank_filename"])

    def test_invalid_page_fails_integrity(self) -> None:
        result = self._evaluate(evidence(page=0))
        self.assertEqual(result.citation_integrity_precision, 0.0)
        self.assertEqual(result.citation_integrity_failures[0].reasons, ["invalid_page"])

    def test_invalid_chunk_fails_integrity(self) -> None:
        result = self._evaluate(evidence(chunk_index=-1))
        self.assertEqual(result.citation_integrity_precision, 0.0)
        self.assertEqual(
            result.citation_integrity_failures[0].reasons,
            ["invalid_chunk_index"],
        )

    def test_zero_citation_denominator_is_safe(self) -> None:
        result = self.evaluator.evaluate(case(), report([]))
        self.assertIsNone(result.citation_integrity_precision)
        self.assertEqual(result.citation_integrity_valid_count, 0)

    def _evaluate(self, actual_evidence: ContractEvidence):
        actual = issue(citations=[actual_evidence])
        return self.evaluator.evaluate(case(), report([actual]))


if __name__ == "__main__":
    unittest.main()
