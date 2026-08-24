"""Content-free LLM call metrics for Agent Core observability."""

from __future__ import annotations

import logging
from collections import OrderedDict
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from decimal import Decimal
from threading import RLock
from time import perf_counter
from typing import Any, Iterator, Literal, Protocol

from openai import APIConnectionError, APIStatusError, APITimeoutError

from app.agent_core.model_costs import ModelCostCalculator

logger = logging.getLogger(__name__)

LLMErrorCategory = Literal["LLM_ERROR", "TIMEOUT", "UNKNOWN"]


@dataclass(frozen=True, slots=True)
class LLMCallMetric:
    run_id: str
    node_name: str
    model_name: str
    duration_ms: float
    input_tokens: int | None
    output_tokens: int | None
    total_tokens: int | None
    success: bool
    error_category: LLMErrorCategory | None


@dataclass(frozen=True, slots=True)
class AgentRunMetrics:
    run_id: str
    total_llm_calls: int
    total_tokens: int | None
    total_duration_ms: float
    node_metrics: tuple[LLMCallMetric, ...]
    estimated_cost: Decimal | None

    def to_evaluation_payload(self) -> dict[str, int | float | str | None]:
        return {
            "llm_calls": self.total_llm_calls,
            "tokens": self.total_tokens,
            "duration_ms": self.total_duration_ms,
            "estimated_cost": (
                str(self.estimated_cost)
                if self.estimated_cost is not None
                else None
            ),
        }


@dataclass(frozen=True, slots=True)
class _ObservedResponse:
    content: str
    model_name: str
    input_tokens: int | None
    output_tokens: int | None
    total_tokens: int | None


@dataclass(frozen=True, slots=True)
class _LLMCallContext:
    run_id: str
    node_name: str


_current_context: ContextVar[_LLMCallContext | None] = ContextVar(
    "agent_core_llm_metric_context",
    default=None,
)


@contextmanager
def llm_metric_context(run_id: str, node_name: str) -> Iterator[None]:
    token = _current_context.set(_LLMCallContext(run_id, node_name))
    try:
        yield
    finally:
        _current_context.reset(token)


class LLMMetricsStore:
    """Thread-safe in-memory metrics grouped by Agent run."""

    def __init__(
        self,
        *,
        cost_calculator: ModelCostCalculator | None = None,
        max_runs: int = 100,
    ) -> None:
        if max_runs <= 0:
            raise ValueError("max_runs must be positive")
        self._metrics: OrderedDict[str, list[LLMCallMetric]] = OrderedDict()
        self._cost_calculator = cost_calculator or ModelCostCalculator()
        self._max_runs = max_runs
        self._lock = RLock()

    def record(self, metric: LLMCallMetric) -> None:
        with self._lock:
            self._metrics.setdefault(metric.run_id, []).append(metric)
            self._metrics.move_to_end(metric.run_id)
            while len(self._metrics) > self._max_runs:
                self._metrics.popitem(last=False)
        logger.info(
            "LLM_METRIC run_id=%s node=%s model=%s duration_ms=%.2f "
            "input_tokens=%s output_tokens=%s total_tokens=%s "
            "success=%s error_category=%s",
            metric.run_id,
            metric.node_name,
            metric.model_name,
            metric.duration_ms,
            metric.input_tokens,
            metric.output_tokens,
            metric.total_tokens,
            str(metric.success).lower(),
            metric.error_category,
        )

    def aggregate(self, run_id: str) -> AgentRunMetrics:
        with self._lock:
            metrics = tuple(self._metrics.get(run_id, ()))
        known_totals = [item.total_tokens for item in metrics]
        total_tokens = (
            sum(item for item in known_totals if item is not None)
            if all(item is not None for item in known_totals)
            else None
        )
        costs = [
            self._cost_calculator.estimate(
                model_name=item.model_name,
                input_tokens=item.input_tokens,
                output_tokens=item.output_tokens,
            )
            for item in metrics
        ]
        estimated_cost = (
            sum((item for item in costs if item is not None), Decimal(0))
            if all(item is not None for item in costs)
            else None
        )
        return AgentRunMetrics(
            run_id=run_id,
            total_llm_calls=len(metrics),
            total_tokens=total_tokens,
            total_duration_ms=sum(item.duration_ms for item in metrics),
            node_metrics=metrics,
            estimated_cost=estimated_cost,
        )


DEFAULT_LLM_METRICS_STORE = LLMMetricsStore()


class JsonLLM(Protocol):
    async def chat_json(self, message: str) -> str: ...


class MetricsInstrumentedLLM:
    """Delegate JSON calls unchanged while recording metadata when in an Agent node."""

    def __init__(self, delegate: JsonLLM, metrics_store: LLMMetricsStore) -> None:
        self._delegate = delegate
        self._metrics_store = metrics_store

    async def chat_json(self, message: str) -> str:
        context = _current_context.get()
        if context is None:
            return await self._delegate.chat_json(message)

        started_at = perf_counter()
        model_name = _model_name(self._delegate)
        try:
            metadata_method = getattr(
                type(self._delegate),
                "chat_json_with_metadata",
                None,
            )
            if metadata_method is None:
                content = await self._delegate.chat_json(message)
                metadata = _ObservedResponse(
                    content=content,
                    model_name=model_name,
                    input_tokens=None,
                    output_tokens=None,
                    total_tokens=None,
                )
            else:
                metadata = await metadata_method(self._delegate, message)
        except BaseException as exc:
            self._safe_record(
                LLMCallMetric(
                    run_id=context.run_id,
                    node_name=context.node_name,
                    model_name=model_name,
                    duration_ms=_elapsed_ms(started_at),
                    input_tokens=None,
                    output_tokens=None,
                    total_tokens=None,
                    success=False,
                    error_category=_classify_llm_error(exc),
                )
            )
            raise

        self._safe_record(
            LLMCallMetric(
                run_id=context.run_id,
                node_name=context.node_name,
                model_name=metadata.model_name,
                duration_ms=_elapsed_ms(started_at),
                input_tokens=metadata.input_tokens,
                output_tokens=metadata.output_tokens,
                total_tokens=metadata.total_tokens,
                success=True,
                error_category=None,
            )
        )
        return metadata.content

    def _safe_record(self, metric: LLMCallMetric) -> None:
        try:
            self._metrics_store.record(metric)
        except Exception:
            logger.error(
                "LLM_METRIC run_id=%s node=%s status=recording_failed",
                metric.run_id,
                metric.node_name,
            )


def _model_name(delegate: object) -> str:
    value = getattr(delegate, "model_name", None)
    return value if isinstance(value, str) and value.strip() else "unknown"


def _classify_llm_error(exc: BaseException) -> LLMErrorCategory:
    current: BaseException | None = exc
    while current is not None:
        if isinstance(current, (APITimeoutError, TimeoutError)):
            return "TIMEOUT"
        if isinstance(current, (APIConnectionError, APIStatusError)):
            return "LLM_ERROR"
        current = current.__cause__
    return "UNKNOWN"


def _elapsed_ms(started_at: float) -> float:
    return max(0.0, (perf_counter() - started_at) * 1000)
