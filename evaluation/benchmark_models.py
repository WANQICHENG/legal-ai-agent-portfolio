"""Content-free models for unified quality, runtime, and cost benchmarks."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class BenchmarkQualityMetrics:
    risk_detection_score: int | None
    citation_score: int | None
    structure_score: int | None
    evidence_page_score: int | None
    evidence_keyword_score: int | None
    overall_score: float | None


@dataclass(frozen=True)
class BenchmarkRuntimeMetrics:
    run_id: str | None
    runtime_status: str | None
    total_duration_ms: float | None
    total_nodes: int | None
    failed_nodes: int | None
    llm_calls: int | None
    total_tokens: int | None


@dataclass(frozen=True)
class BenchmarkCostMetrics:
    model_name: str | None
    estimated_cost: float | None


@dataclass(frozen=True)
class BenchmarkReport:
    case_id: str
    contract_id: str
    created_at: str
    quality_metrics: BenchmarkQualityMetrics
    runtime_metrics: BenchmarkRuntimeMetrics
    cost_metrics: BenchmarkCostMetrics
    status: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class BenchmarkSuiteReport:
    created_at: str
    total_cases: int
    reports: tuple[BenchmarkReport, ...]

    def to_dict(self) -> dict[str, object]:
        return asdict(self)
