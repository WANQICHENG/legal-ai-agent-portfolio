"""Evaluation report aggregation and deterministic JSON serialization."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Sequence

from .benchmark_models import BenchmarkReport, BenchmarkSuiteReport
from .scoring import CaseScores


@dataclass(frozen=True)
class CaseResult:
    case_id: str
    risk_score: int
    citation_score: int
    structure_score: int


@dataclass(frozen=True)
class EvaluationSummary:
    risk_detection_accuracy: float
    citation_accuracy: float
    structure_accuracy: float


@dataclass(frozen=True)
class EvaluationReport:
    total_cases: int
    results: tuple[CaseResult, ...]
    summary: EvaluationSummary

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def build_report(scored_cases: Sequence[tuple[str, CaseScores]]) -> EvaluationReport:
    if not scored_cases:
        raise ValueError("at least one scored case is required")
    results = tuple(CaseResult(case_id, **asdict(scores)) for case_id, scores in scored_cases)
    total = len(results)
    return EvaluationReport(
        total_cases=total,
        results=results,
        summary=EvaluationSummary(
            risk_detection_accuracy=sum(item.risk_score for item in results) / total,
            citation_accuracy=sum(item.citation_score for item in results) / total,
            structure_accuracy=sum(item.structure_score for item in results) / total,
        ),
    )


def write_report(report: EvaluationReport, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(report.to_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def generate_benchmark_report(
    report: BenchmarkReport | BenchmarkSuiteReport,
    output_path: Path | None = None,
) -> Path:
    """Write a unified report separately from the compatible score report."""

    target = (
        output_path
        or Path(__file__).resolve().parent / "reports" / "latest_benchmark.json"
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(report.to_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return target
