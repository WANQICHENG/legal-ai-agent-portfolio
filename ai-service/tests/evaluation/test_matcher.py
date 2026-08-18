import unittest

from app.evaluation.matcher import match_evidence, match_risks
from app.evaluation.schemas import EvidenceMatchKind
from tests.evaluation.helpers import case, evidence, gold_evidence, gold_risk, issue


class EvidenceMatcherTests(unittest.TestCase):
    def test_exact_quote_match(self) -> None:
        self.assertEqual(
            match_evidence(evidence(), gold_evidence()), EvidenceMatchKind.EXACT
        )

    def test_whitespace_normalized_match(self) -> None:
        actual = evidence("付款期限\n为 九十日。")
        self.assertEqual(
            match_evidence(actual, gold_evidence()), EvidenceMatchKind.NORMALIZED
        )

    def test_wrong_document_rejected(self) -> None:
        self.assertIsNone(match_evidence(evidence(document_id="other"), gold_evidence()))

    def test_wrong_page_rejected(self) -> None:
        self.assertIsNone(match_evidence(evidence(page=3), gold_evidence()))

    def test_wrong_chunk_rejected(self) -> None:
        self.assertIsNone(match_evidence(evidence(chunk_index=2), gold_evidence()))

    def test_different_quote_rejected(self) -> None:
        self.assertIsNone(match_evidence(evidence("三十日付款。"), gold_evidence()))


class RiskMatcherTests(unittest.TestCase):
    def test_keyword_and_evidence_match(self) -> None:
        matches = match_risks(case(), [issue()])
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0].gold_risk_id, "PAYMENT_001")

    def test_keyword_match_with_wrong_evidence_rejected(self) -> None:
        actual = issue(citations=[evidence("三十日付款。")])
        self.assertEqual(match_risks(case(), [actual]), [])

    def test_evidence_match_with_unrelated_risk_keywords_rejected(self) -> None:
        actual = issue(risk="办公地址表述不清")
        self.assertEqual(match_risks(case(), [actual]), [])

    def test_one_actual_cannot_match_two_gold_risks(self) -> None:
        second = gold_risk("PAYMENT_002")
        matches = match_risks(case(expected_risks=[gold_risk(), second]), [issue()])
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0].gold_risk_id, "PAYMENT_001")

    def test_one_gold_cannot_match_duplicate_actual_risks(self) -> None:
        matches = match_risks(case(), [issue(), issue()])
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0].actual_issue_index, 0)


if __name__ == "__main__":
    unittest.main()
