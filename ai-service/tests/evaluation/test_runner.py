import unittest

from app.evaluation.runner import AgentEvalRunner
from app.evaluation.schemas import EngineExecution, EvalCase
from tests.evaluation.helpers import case, issue, report


class FakeEngine:
    name = "agent"
    label = "Fake Agent Core v2"

    async def execute(self, eval_case: EvalCase) -> EngineExecution:
        return EngineExecution(
            report=report([issue()]),
            latency_ms=12.5,
            retry_count=1,
            tool_call_count=3,
        )


class AgentEvalRunnerTests(unittest.IsolatedAsyncioTestCase):
    async def test_fake_runner_to_evaluator_to_metrics_pipeline(self) -> None:
        result = await AgentEvalRunner(FakeEngine()).run([case()])

        self.assertEqual(result.engine, "agent")
        self.assertEqual(result.micro.risk_recall, 1.0)
        self.assertEqual(result.micro.gold_citation_accuracy, 1.0)
        self.assertEqual(result.micro.citation_integrity_precision, 1.0)
        self.assertEqual(result.retry_rate, 1.0)
        self.assertEqual(result.average_tool_calls, 3.0)


if __name__ == "__main__":
    unittest.main()
