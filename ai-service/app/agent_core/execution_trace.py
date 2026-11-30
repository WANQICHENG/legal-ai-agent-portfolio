"""Bounded, content-free execution traces for Agent Core runs."""

from __future__ import annotations

import logging
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import RLock
from time import perf_counter
from typing import Literal

from pydantic import ValidationError

from app.agent_core.llm_metrics import (
    AgentRunMetrics,
    DEFAULT_LLM_METRICS_STORE,
    LLMMetricsStore,
)
from app.agent_core.errors import (
    AgentEvidenceError,
    AgentPlanningError,
    AgentReasoningError,
    AgentToolError,
    AgentVerificationError,
)
from app.observability.llm_failure_diagnostics import diagnose_llm_failure

logger = logging.getLogger(__name__)

NodeStatus = Literal["success", "failed", "skipped"]
RunStatus = Literal["running", "success", "failed"]
ErrorCategory = Literal[
    "LLM_ERROR",
    "TIMEOUT",
    "RETRIEVAL_ERROR",
    "VALIDATION_ERROR",
    "UNKNOWN",
]


@dataclass(frozen=True, slots=True)
class AgentNodeTrace:
    node_name: str
    status: NodeStatus
    start_time: datetime
    end_time: datetime
    duration_ms: float
    error_category: ErrorCategory | None = None


@dataclass(frozen=True, slots=True)
class AgentRunTrace:
    run_id: str
    start_time: datetime
    end_time: datetime | None
    duration_ms: float | None
    status: RunStatus
    nodes: tuple[AgentNodeTrace, ...]
    metrics: AgentRunMetrics


@dataclass(slots=True)
class _ActiveNode:
    node_name: str
    start_time: datetime
    started_at: float


@dataclass(slots=True)
class _ActiveRun:
    run_id: str
    start_time: datetime
    started_at: float
    status: RunStatus = "running"
    end_time: datetime | None = None
    duration_ms: float | None = None
    nodes: list[AgentNodeTrace] = field(default_factory=list)
    active_node: _ActiveNode | None = None


class AgentExecutionTraceStore:
    """Keep a bounded set of safe traces in process memory."""

    def __init__(
        self,
        *,
        max_runs: int = 100,
        llm_metrics_store: LLMMetricsStore | None = None,
    ) -> None:
        if max_runs <= 0:
            raise ValueError("max_runs must be positive")
        self._max_runs = max_runs
        self._runs: OrderedDict[str, _ActiveRun] = OrderedDict()
        self._llm_metrics_store = llm_metrics_store or DEFAULT_LLM_METRICS_STORE
        self._lock = RLock()

    def attach_llm_metrics_store(self, metrics_store: LLMMetricsStore) -> None:
        with self._lock:
            self._llm_metrics_store = metrics_store

    def start_run(self, run_id: str) -> None:
        with self._lock:
            self._runs[run_id] = _ActiveRun(
                run_id=run_id,
                start_time=_utc_now(),
                started_at=perf_counter(),
            )
            self._runs.move_to_end(run_id)
            self._trim_completed_runs()
        logger.info("AGENT_TRACE run_id=%s event=start", run_id)

    def start_node(self, run_id: str, node_name: str) -> None:
        with self._lock:
            run = self._require_running(run_id)
            if run.active_node is not None:
                raise RuntimeError("an Agent trace node is already active")
            run.active_node = _ActiveNode(
                node_name=node_name,
                start_time=_utc_now(),
                started_at=perf_counter(),
            )
        logger.info(
            "AGENT_TRACE run_id=%s node=%s event=start",
            run_id,
            node_name,
        )

    def complete_node(self, run_id: str, node_name: str) -> None:
        trace = self._finish_node(run_id, node_name, status="success")
        logger.info(
            "AGENT_TRACE run_id=%s node=%s status=success duration_ms=%.2f",
            run_id,
            node_name,
            trace.duration_ms,
        )

    def fail_node(
        self,
        run_id: str,
        node_name: str,
        exc: BaseException,
    ) -> None:
        category = classify_error(exc)
        trace = self._finish_node(
            run_id,
            node_name,
            status="failed",
            error_category=category,
        )
        logger.warning(
            "AGENT_TRACE run_id=%s node=%s status=failed "
            "duration_ms=%.2f error_category=%s",
            run_id,
            node_name,
            trace.duration_ms,
            category,
        )

    def finish_run(self, run_id: str, *, status: Literal["success", "failed"]) -> None:
        with self._lock:
            run = self._require_running(run_id)
            run.status = status
            run.end_time = _utc_now()
            run.duration_ms = _elapsed_ms(run.started_at)
            duration_ms = run.duration_ms
            self._trim_completed_runs()
        logger.log(
            logging.INFO if status == "success" else logging.WARNING,
            "AGENT_TRACE run_id=%s status=%s duration_ms=%.2f",
            run_id,
            status,
            duration_ms,
        )

    def get(self, run_id: str) -> AgentRunTrace | None:
        with self._lock:
            run = self._runs.get(run_id)
            return _snapshot(run, self._llm_metrics_store) if run is not None else None

    def latest(self) -> AgentRunTrace | None:
        with self._lock:
            if not self._runs:
                return None
            return _snapshot(
                next(reversed(self._runs.values())),
                self._llm_metrics_store,
            )

    def _finish_node(
        self,
        run_id: str,
        node_name: str,
        *,
        status: NodeStatus,
        error_category: ErrorCategory | None = None,
    ) -> AgentNodeTrace:
        with self._lock:
            run = self._require_running(run_id)
            active = run.active_node
            if active is None or active.node_name != node_name:
                raise RuntimeError("Agent trace node lifecycle mismatch")
            trace = AgentNodeTrace(
                node_name=node_name,
                status=status,
                start_time=active.start_time,
                end_time=_utc_now(),
                duration_ms=_elapsed_ms(active.started_at),
                error_category=error_category,
            )
            run.nodes.append(trace)
            run.active_node = None
            return trace

    def _trim_completed_runs(self) -> None:
        while len(self._runs) > self._max_runs:
            completed_run_id = next(
                (
                    candidate_run_id
                    for candidate_run_id, candidate in self._runs.items()
                    if candidate.status != "running"
                ),
                None,
            )
            if completed_run_id is None:
                return
            del self._runs[completed_run_id]

    def _require_running(self, run_id: str) -> _ActiveRun:
        run = self._runs.get(run_id)
        if run is None:
            raise RuntimeError("Agent trace run was not started")
        if run.status != "running":
            raise RuntimeError("Agent trace run is already complete")
        return run


def classify_error(exc: BaseException) -> ErrorCategory:
    """Map exceptions to stable categories without reading their messages."""

    safe_category = diagnose_llm_failure(exc).safe_category
    if safe_category == "llm_timeout":
        return "TIMEOUT"
    if safe_category in {
        "llm_transport",
        "llm_upstream",
        "llm_empty_response",
    }:
        return "LLM_ERROR"
    if isinstance(exc, (AgentEvidenceError, AgentToolError)):
        return "RETRIEVAL_ERROR"
    if safe_category in {
        "llm_structured_output",
        "llm_schema_validation",
        "llm_policy",
    } or isinstance(
        exc,
        (
            ValidationError,
            ValueError,
            TypeError,
            AgentPlanningError,
            AgentReasoningError,
            AgentVerificationError,
        ),
    ):
        return "VALIDATION_ERROR"
    return "UNKNOWN"


def _snapshot(run: _ActiveRun, metrics_store: LLMMetricsStore) -> AgentRunTrace:
    return AgentRunTrace(
        run_id=run.run_id,
        start_time=run.start_time,
        end_time=run.end_time,
        duration_ms=run.duration_ms,
        status=run.status,
        nodes=tuple(run.nodes),
        metrics=metrics_store.aggregate(run.run_id),
    )


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _elapsed_ms(started_at: float) -> float:
    return max(0.0, (perf_counter() - started_at) * 1000)


DEFAULT_AGENT_EXECUTION_TRACE_STORE = AgentExecutionTraceStore()
