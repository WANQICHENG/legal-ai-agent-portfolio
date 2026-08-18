import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from app.evaluation.metrics import aggregate_macro, aggregate_micro
from app.evaluation.reporter import render_terminal_summary, write_json_report
from app.evaluation.schemas import EvalRunResult
from tests.evaluation.test_metrics import result


class ReporterTests(unittest.TestCase):
    def _run(self) -> EvalRunResult:
        cases = [result()]
        return EvalRunResult(
            engine="agent",
            engine_label="Agent Core v2",
            cases=cases,
            micro=aggregate_micro(cases),
            macro=aggregate_macro(cases),
            total_duration_ms=20,
            average_latency_ms=10,
            retry_rate=0,
            average_tool_calls=1,
            max_tool_calls=1,
            timestamp=datetime.now(timezone.utc),
            code_revision="abc123",
        )

    def test_terminal_summary_names_gold_and_integrity_metrics(self) -> None:
        summary = render_terminal_summary(self._run())
        self.assertIn("Risk Recall:                75.00%", summary)
        self.assertIn("Gold Citation Precision:    80.00%", summary)
        self.assertIn("Citation Integrity:         100.00%", summary)
        self.assertIn("affected by Gold coverage", summary)

    def test_json_report_contains_case_detail_and_methodology(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "result.json")
            write_json_report(self._run(), path)
            payload = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(payload["engine"], "agent")
        self.assertEqual(payload["cases"][0]["case_id"], "case")
        self.assertEqual(payload["micro"]["gold_citation_precision"], 0.8)
        self.assertEqual(payload["micro"]["citation_integrity_precision"], 1.0)
        self.assertIn("Gold coverage", payload["metric_definitions"]["gold_citation_accuracy"])


if __name__ == "__main__":
    unittest.main()
