from __future__ import annotations

from decimal import Decimal
import json
from pathlib import Path
from types import SimpleNamespace
import sys
from typing import Any, Mapping


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from evaluation.benchmarking import aggregate_benchmark
from evaluation.n2_models import AUTHORIZED_CONTRACT, BoundEvaluationCase
from evaluation.n2_reporting import RealCaseResult
from evaluation.reporting import build_report, generate_benchmark_report, write_report
from evaluation.runner import RealEvaluationRunner
from evaluation.scoring import CaseScores


CASE_DIRECTORY = REPOSITORY_ROOT / "evaluation" / "datasets" / "cases"


def evaluation_result(*, status: str = "passed") -> RealCaseResult:
    return RealCaseResult(
        case_id="payment-risk-gold-001",
        question="sensitive question must not be copied",
        risk_score=1,
        citation_score=1,
        structure_score=1,
        evidence_page_match_score=1,
        evidence_keyword_match_score=1,
        total_score=5,
        status=status,
    )


def run_observations(*, status: str = "success") -> tuple[object, object]:
    nodes = (
        SimpleNamespace(node_name="planner", status="success"),
        SimpleNamespace(node_name="legal_reasoner", status=status),
        SimpleNamespace(node_name="verifier", status="success"),
    )
    metrics = SimpleNamespace(
        run_id="run-123",
        total_llm_calls=3,
        total_tokens=5200,
        total_duration_ms=18000.0,
        estimated_cost=Decimal("0.002"),
        node_metrics=(
            SimpleNamespace(model_name="deepseek-chat"),
            SimpleNamespace(model_name="deepseek-chat"),
            SimpleNamespace(model_name="deepseek-chat"),
        ),
    )
    trace = SimpleNamespace(
        run_id="run-123",
        status=status,
        duration_ms=19000.0,
        nodes=nodes,
        metrics=metrics,
    )
    return trace, metrics


def test_evaluation_and_runtime_metrics_are_aggregated() -> None:
    trace, metrics = run_observations()

    report = aggregate_benchmark(
        evaluation_result=evaluation_result(),
        contract_id=AUTHORIZED_CONTRACT.contract_id,
        trace=trace,
        run_metrics=metrics,
        created_at="2026-08-20T00:00:00+00:00",
    )

    assert report.status == "success"
    assert report.quality_metrics.overall_score == 1.0
    assert report.runtime_metrics.run_id == "run-123"
    assert report.runtime_metrics.total_nodes == 3
    assert report.runtime_metrics.failed_nodes == 0
    assert report.runtime_metrics.llm_calls == 3
    assert report.runtime_metrics.total_tokens == 5200
    assert report.cost_metrics.model_name == "deepseek-chat"
    assert report.cost_metrics.estimated_cost == 0.002


def test_missing_trace_is_preserved_as_null() -> None:
    report = aggregate_benchmark(
        evaluation_result=evaluation_result(),
        contract_id=AUTHORIZED_CONTRACT.contract_id,
    )

    assert report.status == "success"
    assert report.runtime_metrics.run_id is None
    assert report.runtime_metrics.runtime_status is None
    assert report.runtime_metrics.total_duration_ms is None
    assert report.runtime_metrics.total_nodes is None
    assert report.runtime_metrics.failed_nodes is None


def test_missing_llm_metrics_are_preserved_as_null() -> None:
    trace, _ = run_observations()
    trace_without_metrics = replace_namespace(trace, metrics=None)

    report = aggregate_benchmark(
        evaluation_result=evaluation_result(),
        contract_id=AUTHORIZED_CONTRACT.contract_id,
        trace=trace_without_metrics,
    )

    assert report.runtime_metrics.llm_calls is None
    assert report.runtime_metrics.total_tokens is None
    assert report.cost_metrics.model_name is None
    assert report.cost_metrics.estimated_cost is None


def test_missing_cost_is_preserved_as_null() -> None:
    trace, metrics = run_observations()
    metrics_without_cost = replace_namespace(metrics, estimated_cost=None)

    report = aggregate_benchmark(
        evaluation_result=evaluation_result(),
        contract_id=AUTHORIZED_CONTRACT.contract_id,
        trace=trace,
        run_metrics=metrics_without_cost,
    )

    assert report.cost_metrics.model_name == "deepseek-chat"
    assert report.cost_metrics.estimated_cost is None


def test_failed_runtime_keeps_quality_but_never_reports_success() -> None:
    trace, metrics = run_observations(status="failed")

    report = aggregate_benchmark(
        evaluation_result=evaluation_result(),
        contract_id=AUTHORIZED_CONTRACT.contract_id,
        trace=trace,
        run_metrics=metrics,
    )

    assert report.status == "failed"
    assert report.runtime_metrics.runtime_status == "failed"
    assert report.runtime_metrics.failed_nodes == 1
    assert report.quality_metrics.overall_score == 1.0


def test_failed_evaluation_never_reports_success() -> None:
    report = aggregate_benchmark(
        evaluation_result=evaluation_result(status="failed"),
        contract_id=AUTHORIZED_CONTRACT.contract_id,
    )

    assert report.status == "failed"


def test_benchmark_report_excludes_sensitive_fields(tmp_path: Path) -> None:
    trace, metrics = run_observations()
    report = aggregate_benchmark(
        evaluation_result=evaluation_result(),
        contract_id=AUTHORIZED_CONTRACT.contract_id,
        trace=trace,
        run_metrics=metrics,
    )
    output = tmp_path / "latest_benchmark.json"
    generate_benchmark_report(report, output)
    payload = json.loads(output.read_text(encoding="utf-8"))
    serialized = json.dumps(payload, ensure_ascii=False)

    assert payload["case_id"] == "payment-risk-gold-001"
    assert "sensitive question must not be copied" not in serialized
    forbidden_keys = {
        "question",
        "prompt",
        "contract_content",
        "evidence_quote",
        "model_response",
        "jwt",
    }
    assert not (forbidden_keys & all_keys(payload))


def test_old_latest_json_format_remains_compatible(tmp_path: Path) -> None:
    old_report = build_report([("payment-risk-001", CaseScores(1, 1, 1))])
    output = tmp_path / "latest.json"
    write_report(old_report, output)
    payload = json.loads(output.read_text(encoding="utf-8"))

    assert set(payload) == {"total_cases", "results", "summary"}
    assert "runtime_metrics" not in payload
    assert "cost_metrics" not in payload


def test_real_runner_benchmark_mode_writes_unified_report(tmp_path: Path) -> None:
    output = tmp_path / "latest_benchmark.json"
    trace, metrics = run_observations()
    report = RealEvaluationRunner(
        MockAgentClient(),
        benchmark_observation_provider=lambda case: (trace, metrics),
    ).run_benchmark(CASE_DIRECTORY, output)
    payload = json.loads(output.read_text(encoding="utf-8"))

    assert report.total_cases == 3
    assert payload["total_cases"] == 3
    assert all(item["status"] == "success" for item in payload["reports"])
    assert all("question" not in item for item in payload["reports"])


class MockAgentClient:
    def evaluate(self, case: BoundEvaluationCase) -> Mapping[str, Any]:
        labels = {
            "付款": ("付款期限", 2, "付款期限为九十日"),
            "自动续期": ("自动续期", 3, "合同自动续期"),
            "违约责任": ("违约责任", 4, "违约责任条款"),
        }
        label, page, quote = labels[case.gold.category]
        return {
            "data": {
                "analysis": {
                    "risk_level": case.gold.expected.risk_level,
                    "issues": [
                        {
                            "clause": label,
                            "risk": f"{label}安排需要进一步审查。",
                            "evidence": [
                                {
                                    "document_id": AUTHORIZED_CONTRACT.vector_document_id,
                                    "page": page,
                                    "quote": quote,
                                }
                            ],
                        }
                    ],
                }
            }
        }


def replace_namespace(value: object, **changes: object) -> object:
    attributes = vars(value).copy()
    attributes.update(changes)
    return SimpleNamespace(**attributes)


def all_keys(value: object) -> set[str]:
    if isinstance(value, dict):
        return set(value).union(*(all_keys(item) for item in value.values()))
    if isinstance(value, list):
        return set().union(*(all_keys(item) for item in value))
    return set()
