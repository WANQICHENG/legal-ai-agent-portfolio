import json
import tempfile
import unittest
from pathlib import Path

from app.evaluation.loader import EvalDataError, load_eval_cases
from tests.evaluation.helpers import case


class EvalLoaderTests(unittest.TestCase):
    def test_loads_valid_versioned_case(self) -> None:
        gold_path = Path(__file__).parents[2] / "evals" / "gold"
        cases = load_eval_cases(gold_path)

        self.assertEqual(cases[0].case_id, "citation-v1-gold-contract")
        self.assertEqual(len(cases[0].expected_risks), 3)

    def test_rejects_duplicate_case_id(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            payload = case().model_dump(mode="json")
            Path(directory, "a.json").write_text(json.dumps(payload), encoding="utf-8")
            Path(directory, "b.json").write_text(json.dumps(payload), encoding="utf-8")

            with self.assertRaisesRegex(EvalDataError, "Duplicate case_id"):
                load_eval_cases(directory)

    def test_rejects_duplicate_risk_id(self) -> None:
        payload = case().model_dump(mode="json")
        payload["expected_risks"].append(payload["expected_risks"][0])
        self._assert_invalid(payload, "duplicate risk_id")

    def test_rejects_empty_gold_quote(self) -> None:
        payload = case().model_dump(mode="json")
        payload["expected_risks"][0]["expected_evidence"][0]["quote"] = "  "
        self._assert_invalid(payload, "gold evidence text")

    def test_rejects_invalid_severity_and_unknown_fields(self) -> None:
        payload = case().model_dump(mode="json")
        payload["expected_risks"][0]["severity"] = "severe"
        payload["unexpected"] = True
        self._assert_invalid(payload, "Invalid gold schema")

    def _assert_invalid(self, payload: dict[str, object], message: str) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "gold.json")
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(EvalDataError, message):
                load_eval_cases(path)


if __name__ == "__main__":
    unittest.main()
