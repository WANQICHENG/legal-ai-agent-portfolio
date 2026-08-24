from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock

from app.agent_core.execution_trace import AgentExecutionTraceStore
from app.agent_core.llm_metrics import (
    LLMCallMetric,
    LLMMetricsStore,
    MetricsInstrumentedLLM,
    llm_metric_context,
)
from app.agent_core.model_costs import ModelCostCalculator, ModelCostRate
from app.core.config import Settings
from app.services.llm_service import LLMJSONResponse, LLMService

SENSITIVE_PROMPT = "SENSITIVE_PROMPT_AND_CONTRACT_TEXT"
SENSITIVE_EVIDENCE = "SENSITIVE_EVIDENCE_QUOTE"
SENSITIVE_RESPONSE = "SENSITIVE_MODEL_RESPONSE"
SENSITIVE_ERROR = "SENSITIVE_EXCEPTION_MESSAGE"


class MetadataLLM:
    model_name = "deepseek-chat"

    def __init__(self, responses: list[LLMJSONResponse]) -> None:
        self._responses = list(responses)

    async def chat_json_with_metadata(self, message: str) -> LLMJSONResponse:
        return self._responses.pop(0)

    async def chat_json(self, message: str) -> str:
        raise AssertionError("metadata-aware path should be used")


class NoUsageLLM(MetadataLLM):
    def __init__(self) -> None:
        super().__init__(
            [
                LLMJSONResponse(
                    content='{"status":"ok"}',
                    model_name="deepseek-chat",
                    input_tokens=None,
                    output_tokens=None,
                    total_tokens=None,
                )
            ]
        )


class FailingLLM:
    model_name = "deepseek-chat"

    def __init__(self) -> None:
        self.failure = RuntimeError(SENSITIVE_ERROR)

    async def chat_json(self, message: str) -> str:
        raise self.failure


class LLMMetricsTest(unittest.IsolatedAsyncioTestCase):
    async def test_successful_llm_call_records_provider_usage(self) -> None:
        store = LLMMetricsStore()
        llm = MetricsInstrumentedLLM(
            MetadataLLM(
                [
                    LLMJSONResponse(
                        content='{"status":"ok"}',
                        model_name="deepseek-chat",
                        input_tokens=120,
                        output_tokens=30,
                        total_tokens=150,
                    )
                ]
            ),
            store,
        )

        with llm_metric_context("run-success", "planner"):
            result = await llm.chat_json(SENSITIVE_PROMPT)

        self.assertEqual(result, '{"status":"ok"}')
        metric = store.aggregate("run-success").node_metrics[0]
        self.assertEqual(metric.input_tokens, 120)
        self.assertEqual(metric.output_tokens, 30)
        self.assertEqual(metric.total_tokens, 150)
        self.assertTrue(metric.success)
        self.assertIsNone(metric.error_category)

    async def test_missing_usage_metadata_is_recorded_as_none(self) -> None:
        store = LLMMetricsStore()
        llm = MetricsInstrumentedLLM(NoUsageLLM(), store)

        with llm_metric_context("run-no-usage", "legal_reasoner"):
            await llm.chat_json(SENSITIVE_PROMPT)

        metric = store.aggregate("run-no-usage").node_metrics[0]
        self.assertIsNone(metric.input_tokens)
        self.assertIsNone(metric.output_tokens)
        self.assertIsNone(metric.total_tokens)
        self.assertIsNone(store.aggregate("run-no-usage").total_tokens)

    async def test_llm_failure_is_recorded_and_original_exception_propagates(self) -> None:
        store = LLMMetricsStore()
        delegate = FailingLLM()
        llm = MetricsInstrumentedLLM(delegate, store)

        with self.assertRaises(RuntimeError) as raised:
            with llm_metric_context("run-failure", "verifier"):
                await llm.chat_json(SENSITIVE_PROMPT)

        self.assertIs(raised.exception, delegate.failure)
        metric = store.aggregate("run-failure").node_metrics[0]
        self.assertFalse(metric.success)
        self.assertEqual(metric.error_category, "UNKNOWN")
        self.assertIsNone(metric.total_tokens)

    async def test_metrics_contain_neither_prompt_nor_evidence(self) -> None:
        store = LLMMetricsStore()
        llm = MetricsInstrumentedLLM(
            MetadataLLM(
                [
                    LLMJSONResponse(
                        content=SENSITIVE_RESPONSE,
                        model_name="deepseek-chat",
                        input_tokens=10,
                        output_tokens=5,
                        total_tokens=15,
                    )
                ]
            ),
            store,
        )

        with llm_metric_context("run-safe", "legal_reasoner"):
            await llm.chat_json(f"{SENSITIVE_PROMPT} {SENSITIVE_EVIDENCE}")

        metric = store.aggregate("run-safe").node_metrics[0]
        serialized = repr(metric)
        self.assertNotIn(SENSITIVE_PROMPT, serialized)
        self.assertNotIn(SENSITIVE_EVIDENCE, serialized)
        self.assertNotIn(SENSITIVE_RESPONSE, serialized)
        self.assertNotIn(SENSITIVE_ERROR, serialized)
        self.assertEqual(
            set(metric.__dataclass_fields__),
            {
                "run_id",
                "node_name",
                "model_name",
                "duration_ms",
                "input_tokens",
                "output_tokens",
                "total_tokens",
                "success",
                "error_category",
            },
        )

    async def test_multiple_node_metrics_aggregate_correctly(self) -> None:
        store = LLMMetricsStore()
        llm = MetricsInstrumentedLLM(
            MetadataLLM(
                [
                    LLMJSONResponse("{}", "deepseek-chat", 100, 20, 120),
                    LLMJSONResponse("{}", "deepseek-chat", 200, 40, 240),
                    LLMJSONResponse("{}", "deepseek-chat", 300, 60, 360),
                ]
            ),
            store,
        )

        for node_name in ("planner", "legal_reasoner", "verifier"):
            with llm_metric_context("run-aggregate", node_name):
                await llm.chat_json(SENSITIVE_PROMPT)

        aggregate = store.aggregate("run-aggregate")
        self.assertEqual(aggregate.total_llm_calls, 3)
        self.assertEqual(aggregate.total_tokens, 720)
        self.assertGreaterEqual(aggregate.total_duration_ms, 0)
        self.assertEqual(
            aggregate.to_evaluation_payload()["llm_calls"],
            3,
        )
        self.assertEqual(
            [metric.node_name for metric in aggregate.node_metrics],
            ["planner", "legal_reasoner", "verifier"],
        )

    async def test_llm_service_reads_openai_style_usage_without_estimation(self) -> None:
        service = LLMService(
            Settings(
                deepseek_api_key="test-key",
                deepseek_base_url="https://example.test",
                deepseek_model="deepseek-chat",
            )
        )
        service._client.chat.completions.create = AsyncMock(
            return_value=SimpleNamespace(
                model="deepseek-chat",
                usage=SimpleNamespace(
                    prompt_tokens=321,
                    completion_tokens=79,
                    total_tokens=400,
                ),
                choices=[
                    SimpleNamespace(
                        finish_reason="stop",
                        message=SimpleNamespace(content='{"status":"ok"}'),
                    )
                ],
            )
        )

        metadata = await service.chat_json_with_metadata("return JSON")

        self.assertEqual(metadata.input_tokens, 321)
        self.assertEqual(metadata.output_tokens, 79)
        self.assertEqual(metadata.total_tokens, 400)
        self.assertEqual(metadata.model_name, "deepseek-chat")

    def test_cost_calculator_uses_explicit_model_configuration(self) -> None:
        calculator = ModelCostCalculator(
            {
                "deepseek-chat": ModelCostRate(
                    input_per_million_tokens=Decimal("0.25"),
                    output_per_million_tokens=Decimal("0.50"),
                )
            }
        )

        estimated = calculator.estimate(
            model_name="deepseek-chat",
            input_tokens=1_000_000,
            output_tokens=2_000_000,
        )

        self.assertEqual(estimated, Decimal("1.25"))
        self.assertIsNone(
            calculator.estimate(
                model_name="unconfigured-model",
                input_tokens=1_000_000,
                output_tokens=1_000_000,
            )
        )

    def test_run_metrics_are_embedded_in_internal_execution_trace(self) -> None:
        metrics_store = LLMMetricsStore()
        trace_store = AgentExecutionTraceStore(llm_metrics_store=metrics_store)
        trace_store.start_run("trace-with-metrics")
        metrics_store.record(
            LLMCallMetric(
                run_id="trace-with-metrics",
                node_name="planner",
                model_name="deepseek-chat",
                duration_ms=12.5,
                input_tokens=10,
                output_tokens=5,
                total_tokens=15,
                success=True,
                error_category=None,
            )
        )
        trace_store.finish_run("trace-with-metrics", status="success")

        trace = trace_store.get("trace-with-metrics")
        self.assertIsNotNone(trace)
        assert trace is not None
        self.assertEqual(trace.metrics.total_llm_calls, 1)
        self.assertEqual(trace.metrics.total_tokens, 15)
        self.assertEqual(trace.metrics.total_duration_ms, 12.5)


if __name__ == "__main__":
    unittest.main()
