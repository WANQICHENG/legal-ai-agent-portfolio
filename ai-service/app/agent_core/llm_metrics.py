"""Content-free LLM call metrics for Agent Core observability."""

from __future__ import annotations

import logging
from collections import OrderedDict
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from decimal import Decimal
from inspect import Parameter, signature
from threading import RLock
from time import perf_counter
from typing import Any, Iterator, Literal, Protocol

from app.agent_core.model_costs import ModelCostCalculator
from app.observability.llm_failure_diagnostics import diagnose_llm_failure
from app.observability.llm_response_envelope import LLMResponseEnvelopeDiagnostic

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
    configured_max_output_tokens: int | None = None
    finish_reason: str | None = None
    output_budget_utilization: float | None = None
    configured_timeout_ms: int | None = None
    timeout_stage: str | None = None
    timeout_type: str | None = None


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
    response_envelope: LLMResponseEnvelopeDiagnostic | None = None
    configured_max_output_tokens: int | None = None
    configured_timeout_ms: int | None = None


@dataclass(frozen=True, slots=True)
class _LLMCallContext:
    run_id: str
    node_name: str


_current_context: ContextVar[_LLMCallContext | None] = ContextVar(
    "agent_core_llm_metric_context",
    default=None,
)
_last_response_envelope: ContextVar[LLMResponseEnvelopeDiagnostic | None] = (
    ContextVar("agent_core_last_llm_response_envelope", default=None)
)


def clear_llm_response_envelope() -> None:
    _last_response_envelope.set(None)


def last_llm_response_envelope() -> LLMResponseEnvelopeDiagnostic | None:
    return _last_response_envelope.get()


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
            "success=%s error_category=%s configured_max_output_tokens=%s "
            "finish_reason=%s output_budget_utilization=%s configured_timeout_ms=%s "
            "timeout_stage=%s timeout_type=%s",
            metric.run_id,
            metric.node_name,
            metric.model_name,
            metric.duration_ms,
            metric.input_tokens,
            metric.output_tokens,
            metric.total_tokens,
            str(metric.success).lower(),
            metric.error_category,
            metric.configured_max_output_tokens,
            metric.finish_reason,
            metric.output_budget_utilization,
            metric.configured_timeout_ms,
            metric.timeout_stage,
            metric.timeout_type,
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
    async def chat_json(
        self,
        message: str,
        *,
        max_tokens: int,
        timeout_seconds: float,
        thinking_mode: Literal["enabled", "disabled"] | None = None,
    ) -> str: ...


class MetricsInstrumentedLLM:
    """Delegate JSON calls unchanged while recording metadata when in an Agent node."""

    def __init__(self, delegate: JsonLLM, metrics_store: LLMMetricsStore) -> None:
        self._delegate = delegate
        self._metrics_store = metrics_store

    async def chat_json(
        self,
        message: str,
        *,
        max_tokens: int | None = None,
        timeout_seconds: float | None = None,
        thinking_mode: Literal["enabled", "disabled"] | None = None,
    ) -> str:
        context = _current_context.get()
        if context is None:
            return await _delegate_chat_json(
                self._delegate,
                message,
                max_tokens=max_tokens,
                timeout_seconds=timeout_seconds,
                thinking_mode=thinking_mode,
            )

        clear_llm_response_envelope()
        started_at = perf_counter()
        model_name = _model_name(self._delegate)
        try:
            metadata_method = getattr(
                type(self._delegate),
                "chat_json_with_metadata",
                None,
            )
            if metadata_method is None:
                content = await _delegate_chat_json(
                    self._delegate,
                    message,
                    max_tokens=max_tokens,
                    timeout_seconds=timeout_seconds,
                    thinking_mode=thinking_mode,
                )
                metadata = _ObservedResponse(
                    content=content,
                    model_name=model_name,
                    input_tokens=None,
                    output_tokens=None,
                    total_tokens=None,
                    configured_max_output_tokens=max_tokens,
                    configured_timeout_ms=(
                        int(timeout_seconds * 1000)
                        if timeout_seconds is not None
                        else None
                    ),
                )
            elif (
                max_tokens is None
                and timeout_seconds is None
                and thinking_mode is None
            ):
                metadata = await metadata_method(self._delegate, message)
            else:
                metadata_kwargs: dict[str, object] = {}
                if max_tokens is not None:
                    metadata_kwargs["max_tokens"] = max_tokens
                if timeout_seconds is not None:
                    metadata_kwargs["timeout_seconds"] = timeout_seconds
                if thinking_mode is not None and _accepts_keyword(
                    metadata_method,
                    "thinking_mode",
                ):
                    metadata_kwargs["thinking_mode"] = thinking_mode
                metadata = await metadata_method(
                    self._delegate,
                    message,
                    **metadata_kwargs,
                )
        except BaseException as exc:
            details = diagnose_llm_failure(exc)
            envelope = details.response_envelope
            self._safe_record(
                LLMCallMetric(
                    run_id=context.run_id,
                    node_name=context.node_name,
                    model_name=model_name,
                    duration_ms=_elapsed_ms(started_at),
                    input_tokens=(
                        envelope.input_tokens if envelope is not None else None
                    ),
                    output_tokens=(
                        envelope.output_tokens if envelope is not None else None
                    ),
                    total_tokens=(
                        envelope.total_tokens if envelope is not None else None
                    ),
                    success=False,
                    error_category=_category_from_safe(details.safe_category),
                    configured_max_output_tokens=(
                        envelope.configured_max_output_tokens
                        if envelope is not None
                        else max_tokens
                    ),
                    finish_reason=(
                        envelope.finish_reason if envelope is not None else None
                    ),
                    output_budget_utilization=(
                        envelope.output_budget_utilization
                        if envelope is not None
                        else None
                    ),
                    configured_timeout_ms=(
                        envelope.configured_timeout_ms
                        if envelope is not None
                        else (
                            int(timeout_seconds * 1000)
                            if timeout_seconds is not None
                            else None
                        )
                    ),
                    timeout_stage=_timeout_stage(details.root_cause_class),
                    timeout_type=(
                        details.root_cause_class
                        if details.safe_category == "llm_timeout"
                        else None
                    ),
                )
            )
            raise

        response_envelope = getattr(metadata, "response_envelope", None)
        configured_max_output_tokens = getattr(
            metadata,
            "configured_max_output_tokens",
            max_tokens,
        )
        configured_timeout_ms = getattr(
            metadata,
            "configured_timeout_ms",
            (
                int(timeout_seconds * 1000)
                if timeout_seconds is not None
                else None
            ),
        )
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
                configured_max_output_tokens=configured_max_output_tokens,
                finish_reason=(
                    response_envelope.finish_reason
                    if isinstance(
                        response_envelope, LLMResponseEnvelopeDiagnostic
                    )
                    else None
                ),
                configured_timeout_ms=configured_timeout_ms,
                output_budget_utilization=(
                    response_envelope.output_budget_utilization
                    if isinstance(
                        response_envelope, LLMResponseEnvelopeDiagnostic
                    )
                    else _output_budget_utilization(
                        metadata.output_tokens,
                        configured_max_output_tokens,
                    )
                ),
            )
        )
        if isinstance(response_envelope, LLMResponseEnvelopeDiagnostic):
            _last_response_envelope.set(response_envelope)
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


async def _delegate_chat_json(
    delegate: JsonLLM,
    message: str,
    *,
    max_tokens: int | None,
    timeout_seconds: float | None,
    thinking_mode: Literal["enabled", "disabled"] | None,
) -> str:
    kwargs: dict[str, object] = {}
    if max_tokens is not None:
        kwargs["max_tokens"] = max_tokens
    if timeout_seconds is not None:
        kwargs["timeout_seconds"] = timeout_seconds
    if thinking_mode is not None and _accepts_keyword(
        delegate.chat_json,
        "thinking_mode",
    ):
        kwargs["thinking_mode"] = thinking_mode
    return await delegate.chat_json(message, **kwargs)  # type: ignore[arg-type]


def _accepts_keyword(callable_object: object, keyword: str) -> bool:
    try:
        parameters = signature(callable_object).parameters.values()
    except (TypeError, ValueError):
        return True
    return any(
        parameter.name == keyword or parameter.kind is Parameter.VAR_KEYWORD
        for parameter in parameters
    )


def _output_budget_utilization(
    output_tokens: int | None,
    configured_max_output_tokens: int | None,
) -> float | None:
    if output_tokens is None or configured_max_output_tokens is None:
        return None
    if configured_max_output_tokens <= 0:
        return None
    return output_tokens / configured_max_output_tokens


def _timeout_stage(root_cause_class: str) -> str | None:
    stages = {
        "ReadTimeout": "read",
        "ConnectTimeout": "connect",
        "WriteTimeout": "write",
        "PoolTimeout": "pool",
        "TimeoutError": "unknown",
        "APITimeoutError": "unknown",
    }
    return stages.get(root_cause_class)


def _model_name(delegate: object) -> str:
    value = getattr(delegate, "model_name", None)
    return value if isinstance(value, str) and value.strip() else "unknown"


def _classify_llm_error(exc: BaseException) -> LLMErrorCategory:
    return _category_from_safe(diagnose_llm_failure(exc).safe_category)


def _category_from_safe(safe_category: str) -> LLMErrorCategory:
    if safe_category == "llm_timeout":
        return "TIMEOUT"
    if safe_category in {
        "llm_transport",
        "llm_upstream",
        "llm_empty_response",
    }:
        return "LLM_ERROR"
    return "UNKNOWN"


def _elapsed_ms(started_at: float) -> float:
    return max(0.0, (perf_counter() - started_at) * 1000)
