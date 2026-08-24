"""Deterministic aggregation of Evaluation results and safe Agent observations."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Sequence

from .benchmark_models import (
    BenchmarkCostMetrics,
    BenchmarkQualityMetrics,
    BenchmarkReport,
    BenchmarkRuntimeMetrics,
    BenchmarkSuiteReport,
)


def aggregate_benchmark(
    *,
    evaluation_result: object,
    contract_id: str,
    trace: object | None = None,
    run_metrics: object | None = None,
    created_at: str | None = None,
) -> BenchmarkReport:
    """Create one content-free benchmark without inventing missing observations."""

    quality = _quality_metrics(evaluation_result)
    trace_metrics = getattr(trace, "metrics", None) if trace is not None else None
    effective_metrics = run_metrics if run_metrics is not None else trace_metrics

    runtime_status = _runtime_status(trace)
    runtime = BenchmarkRuntimeMetrics(
        run_id=_optional_text(
            getattr(trace, "run_id", None)
            if trace is not None
            else getattr(effective_metrics, "run_id", None)
        ),
        runtime_status=runtime_status,
        total_duration_ms=_optional_number(
            getattr(trace, "duration_ms", None) if trace is not None else None
        ),
        total_nodes=(
            len(getattr(trace, "nodes", ()))
            if trace is not None and hasattr(trace, "nodes")
            else None
        ),
        failed_nodes=(
            sum(
                getattr(node, "status", None) == "failed"
                for node in getattr(trace, "nodes", ())
            )
            if trace is not None and hasattr(trace, "nodes")
            else None
        ),
        llm_calls=_optional_int(
            getattr(effective_metrics, "total_llm_calls", None)
            if effective_metrics is not None
            else None
        ),
        total_tokens=_optional_int(
            getattr(effective_metrics, "total_tokens", None)
            if effective_metrics is not None
            else None
        ),
    )
    cost = BenchmarkCostMetrics(
        model_name=_single_model_name(effective_metrics),
        estimated_cost=_optional_cost(
            getattr(effective_metrics, "estimated_cost", None)
            if effective_metrics is not None
            else None
        ),
    )

    evaluation_status = getattr(evaluation_result, "status", None)
    status = (
        "success"
        if evaluation_status in {"passed", "success"} and runtime_status != "failed"
        else "failed"
    )
    return BenchmarkReport(
        case_id=str(getattr(evaluation_result, "case_id")),
        contract_id=contract_id,
        created_at=created_at or datetime.now(timezone.utc).isoformat(),
        quality_metrics=quality,
        runtime_metrics=runtime,
        cost_metrics=cost,
        status=status,
    )


def build_benchmark_suite(
    reports: Sequence[BenchmarkReport],
    *,
    created_at: str | None = None,
) -> BenchmarkSuiteReport:
    if not reports:
        raise ValueError("at least one benchmark report is required")
    return BenchmarkSuiteReport(
        created_at=created_at or datetime.now(timezone.utc).isoformat(),
        total_cases=len(reports),
        reports=tuple(reports),
    )


def _quality_metrics(result: object) -> BenchmarkQualityMetrics:
    scores = (
        _optional_int(getattr(result, "risk_score", None)),
        _optional_int(getattr(result, "citation_score", None)),
        _optional_int(getattr(result, "structure_score", None)),
        _optional_int(getattr(result, "evidence_page_match_score", None)),
        _optional_int(getattr(result, "evidence_keyword_match_score", None)),
    )
    total = _optional_number(getattr(result, "total_score", None))
    overall = total / len(scores) if total is not None else None
    return BenchmarkQualityMetrics(
        risk_detection_score=scores[0],
        citation_score=scores[1],
        structure_score=scores[2],
        evidence_page_score=scores[3],
        evidence_keyword_score=scores[4],
        overall_score=overall,
    )


def _runtime_status(trace: object | None) -> str | None:
    if trace is None:
        return None
    value = getattr(trace, "status", None)
    return value if value in {"success", "failed"} else None


def _single_model_name(metrics: object | None) -> str | None:
    if metrics is None:
        return None
    names = {
        name.strip()
        for item in getattr(metrics, "node_metrics", ())
        if isinstance((name := getattr(item, "model_name", None)), str)
        and name.strip()
    }
    return next(iter(names)) if len(names) == 1 else None


def _optional_text(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _optional_int(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _optional_number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _optional_cost(value: Any) -> float | None:
    if isinstance(value, Decimal):
        return float(value)
    return _optional_number(value)
