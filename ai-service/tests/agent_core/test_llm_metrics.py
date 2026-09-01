from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock

import httpx
from openai import APITimeoutError

from app.agent_core.execution_trace import AgentExecutionTraceStore
from app.agent_core.llm_metrics import (
    LLMCallMetric,
    LLMMetricsStore,
    MetricsInstrumentedLLM,
    last_llm_response_envelope,
    llm_metric_context,
)
from app.agent_core.model_costs import ModelCostCalculator, ModelCostRate
from app.core.config import Settings
from app.observability.llm_response_envelope import LLMResponseEnvelopeDiagnostic
from app.services.llm_service import (
    LLMJSONResponse,
    LLMService,
    LLMServiceError,
)

SENSITIVE_PROMPT = "SENSITIVE_PROMPT_AND_CONTRACT_TEXT"
SENSITIVE_EVIDENCE = "SENSITIVE_EVIDENCE_QUOTE"
SENSITIVE_RESPONSE = "SENSITIVE_MODEL_RESPONSE"
SENSITIVE_ERROR = "SENSITIVE_EXCEPTION_MESSAGE"


class MetadataLLM:
    model_name = "deepseek-chat"

    def __init__(self, responses: list[LLMJSONResponse]) -> None:
        self._responses = list(responses)

    async def chat_json_with_metadata(
        self, message: str, *, max_tokens: int = 4096, timeout_seconds: float = 60.0
    ) -> LLMJSONResponse:
        return self._responses.pop(0)

    async def chat_json(
        self, message: str, *, max_tokens: int = 4096, timeout_seconds: float = 60.0
    ) -> str:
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

    async def chat_json(
        self, message: str, *, max_tokens: int = 4096, timeout_seconds: float = 60.0
    ) -> str:
        raise self.failure


class ReadTimeoutFailingLLM:
    model_name = "deepseek-v4-flash"

    def __init__(self) -> None:
        self.calls = 0
        request = httpx.Request(
            "POST", "https://api.deepseek.com/chat/completions"
        )
        root = httpx.ReadTimeout("safe", request=request)
        sdk_error = APITimeoutError(request=request)
        sdk_error.__cause__ = root
        self.failure = LLMServiceError("safe")
        self.failure.__cause__ = sdk_error

    async def chat_json(
        self,
        message: str,
        *,
        max_tokens: int = 4096,
        timeout_seconds: float = 60.0,
    ) -> str:
        self.calls += 1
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

    async def test_safe_response_envelope_is_available_to_current_node(self) -> None:
        envelope = LLMResponseEnvelopeDiagnostic(
            choice_count=1, first_choice_present=True, message_present=True,
            content_field_present=True, content_present=True, content_length=2,
            content_type="str", finish_reason="length", usage_present=True,
            input_tokens=10, output_tokens=20, total_tokens=30,
            response_model="deepseek-chat", provider="deepseek", duration_ms=1.0,
            reasoning_content_present=False, reasoning_content_length=None,
            tool_calls_present=False, tool_call_count=None, refusal_present=False,
            refusal_length=None, request_id="req_safe", empty_response_subtype=None,
        )
        llm = MetricsInstrumentedLLM(
            MetadataLLM([LLMJSONResponse("{}", "deepseek-chat", 10, 20, 30, envelope)]),
            LLMMetricsStore(),
        )

        with llm_metric_context("run-envelope", "legal_reasoner"):
            await llm.chat_json(SENSITIVE_PROMPT)
            observed = last_llm_response_envelope()

        self.assertIs(observed, envelope)
        self.assertEqual(observed.finish_reason, "length")
        self.assertEqual(observed.output_tokens, 20)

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

    async def test_read_timeout_records_safe_stage_without_retry(self) -> None:
        store = LLMMetricsStore()
        delegate = ReadTimeoutFailingLLM()
        llm = MetricsInstrumentedLLM(delegate, store)

        with self.assertRaises(LLMServiceError):
            with llm_metric_context("run-read-timeout", "legal_reasoner"):
                await llm.chat_json(
                    SENSITIVE_PROMPT,
                    max_tokens=8192,
                    timeout_seconds=90.0,
                )

        self.assertEqual(delegate.calls, 1)
        metric = store.aggregate("run-read-timeout").node_metrics[0]
        self.assertEqual(metric.error_category, "TIMEOUT")
        self.assertEqual(metric.configured_max_output_tokens, 8192)
        self.assertEqual(metric.configured_timeout_ms, 90000)
        self.assertEqual(metric.timeout_stage, "read")
        self.assertEqual(metric.timeout_type, "ReadTimeout")
        self.assertIsNone(metric.output_tokens)
        self.assertNotIn(SENSITIVE_PROMPT, repr(metric))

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
                "configured_max_output_tokens",
                "finish_reason",
                "output_budget_utilization",
                "configured_timeout_ms",
                "timeout_stage",
                "timeout_type",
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
        self.assertEqual(
            service._client.chat.completions.create.await_args.kwargs["max_tokens"],
            4096,
        )
        self.assertEqual(
            service._client.chat.completions.create.await_args.kwargs["timeout"],
            60.0,
        )

    async def test_explicit_output_budget_is_forwarded_and_observed(self) -> None:
        service = LLMService(
            Settings(
                deepseek_api_key="test-key",
                deepseek_base_url="https://example.test",
                deepseek_model="deepseek-v4-flash",
            )
        )
        service._client.chat.completions.create = AsyncMock(
            return_value=SimpleNamespace(
                model="deepseek-v4-flash",
                usage=SimpleNamespace(
                    prompt_tokens=100, completion_tokens=2048, total_tokens=2148
                ),
                choices=[
                    SimpleNamespace(
                        finish_reason="stop",
                        message=SimpleNamespace(content="{}"),
                    )
                ],
            )
        )

        metadata = await service.chat_json_with_metadata(
            "return JSON", max_tokens=8192, timeout_seconds=90.0
        )

        self.assertEqual(
            service._client.chat.completions.create.await_args.kwargs["max_tokens"],
            8192,
        )
        self.assertEqual(metadata.configured_max_output_tokens, 8192)
        self.assertEqual(metadata.configured_timeout_ms, 90000)
        self.assertEqual(
            service._client.chat.completions.create.await_args.kwargs["timeout"],
            90.0,
        )
        self.assertEqual(
            service._client.chat.completions.create.await_count, 1
        )
        self.assertIsNotNone(metadata.response_envelope)
        assert metadata.response_envelope is not None
        self.assertEqual(
            metadata.response_envelope.configured_max_output_tokens, 8192
        )
        self.assertEqual(metadata.response_envelope.configured_timeout_ms, 90000)
        self.assertEqual(metadata.response_envelope.finish_reason, "stop")
        self.assertEqual(metadata.response_envelope.output_budget_utilization, 0.25)

    async def test_metrics_record_explicit_budget_and_utilization(self) -> None:
        store = LLMMetricsStore()
        llm = MetricsInstrumentedLLM(
            MetadataLLM(
                [
                    LLMJSONResponse(
                        content="{}",
                        model_name="deepseek-v4-flash",
                        input_tokens=100,
                        output_tokens=4096,
                        total_tokens=4196,
                        configured_max_output_tokens=8192,
                        configured_timeout_ms=90000,
                    )
                ]
            ),
            store,
        )

        with llm_metric_context("run-budget", "legal_reasoner"):
            await llm.chat_json(
                SENSITIVE_PROMPT, max_tokens=8192, timeout_seconds=90.0
            )

        metric = store.aggregate("run-budget").node_metrics[0]
        self.assertEqual(metric.configured_max_output_tokens, 8192)
        self.assertEqual(metric.output_tokens, 4096)
        self.assertEqual(metric.output_budget_utilization, 0.5)
        self.assertEqual(metric.configured_timeout_ms, 90000)

    async def test_unbounded_or_invalid_output_budget_is_rejected(self) -> None:
        service = LLMService(
            Settings(
                deepseek_api_key="test-key",
                deepseek_base_url="https://example.test",
                deepseek_model="deepseek-v4-flash",
            )
        )

        for invalid in (None, 0, -1, True):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    await service.chat_json_with_metadata(
                        "return JSON", max_tokens=invalid  # type: ignore[arg-type]
                    )

    async def test_unbounded_or_excessive_timeout_is_rejected(self) -> None:
        service = LLMService(
            Settings(
                deepseek_api_key="test-key",
                deepseek_base_url="https://example.test",
                deepseek_model="deepseek-v4-flash",
            )
        )

        for invalid in (None, 0, -1, float("inf"), 600, True):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    await service.chat_json_with_metadata(
                        "return JSON",
                        timeout_seconds=invalid,  # type: ignore[arg-type]
                    )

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
