from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import sys
from typing import Any, Mapping


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from evaluation.legal_eval_models import load_legal_gold_dataset
from evaluation.legal_eval_runner import (
    BaselineFileAgentAdapter,
    LegalEvaluationRunner,
)


DATASET_DIR = REPOSITORY_ROOT / "evaluation" / "datasets" / "legal_agent"
GOLD_PATH = DATASET_DIR / "gold_cases.json"
BASELINE_PATH = DATASET_DIR / "baseline_predictions.json"


class StaticAdapter:
    def __init__(self, response: Mapping[str, Any]) -> None:
        self.response = response
        self.calls = 0

    def execute(self, case: object, question: object, run_number: int) -> Mapping[str, Any]:
        del case, question, run_number
        self.calls += 1
        return self.response


def first_observation() -> dict[str, Any]:
    payload = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    return deepcopy(payload["observations"]["saas_payment_001"])


def evaluate_first(response: Mapping[str, Any]):
    case = load_legal_gold_dataset(GOLD_PATH).cases[0]
    adapter = StaticAdapter(response)
    result = LegalEvaluationRunner(adapter)._evaluate_case(case)
    assert adapter.calls == 3
    return result


def all_keys(value: object) -> set[str]:
    if isinstance(value, dict):
        return set(value).union(*(all_keys(item) for item in value.values()))
    if isinstance(value, list):
        return set().union(*(all_keys(item) for item in value))
    return set()


def test_dataset_loads_six_sample_only_cases_and_contracts_exist() -> None:
    dataset = load_legal_gold_dataset(GOLD_PATH)

    assert dataset.sample_only is True
    assert len(dataset.cases) == 6
    assert {case.contract_type for case in dataset.cases} == {
        "saas", "nda", "service_agreement"
    }
    assert all((DATASET_DIR / case.contract_file).is_file() for case in dataset.cases)


def test_baseline_metrics_and_three_run_consistency_are_deterministic(tmp_path: Path) -> None:
    output = tmp_path / "latest_legal_eval.json"

    report = LegalEvaluationRunner(
        BaselineFileAgentAdapter(BASELINE_PATH)
    ).run(GOLD_PATH, output)

    assert report.cases == 6
    assert report.metrics["risk_precision"] == 1.0
    assert report.metrics["risk_recall"] == 1.0
    assert report.metrics["risk_f1"] == 1.0
    assert report.metrics["severity_accuracy"] == 1.0
    assert report.metrics["evidence_coverage"] == 1.0
    assert report.metrics["citation_accuracy"] == 1.0
    assert report.metrics["unsupported_claim_rate"] == 0.0
    assert report.metrics["risk_category_similarity"] == 1.0
    assert report.metrics["severity_agreement"] == 1.0
    assert report.metrics["citation_stability"] == 1.0
    assert all(result.runtime["runs_observed"] == 3 for result in report.results)


def test_missing_evidence_fails_coverage_and_is_unsupported() -> None:
    response = first_observation()
    response["issues"][0]["evidence"] = []

    result = evaluate_first(response)

    assert result.metrics["evidence_coverage"] == 0.0
    assert result.metrics["citation_accuracy"] < 1.0
    assert result.metrics["unsupported_claim_rate"] == 1.0


def test_invalid_page_and_chunk_fail_contract_citation() -> None:
    response = first_observation()
    response["issues"][0]["evidence"][0]["page"] = 99
    response["issues"][0]["evidence"][0]["chunk_index"] = -1

    result = evaluate_first(response)

    assert result.metrics["evidence_coverage"] == 0.0
    assert result.metrics["citation_accuracy"] < 1.0


def test_missing_legal_citation_is_an_unsupported_claim() -> None:
    response = first_observation()
    response["issues"][0]["legal_citations"] = []
    response["sources"] = []

    result = evaluate_first(response)

    assert result.metrics["unsupported_claim_rate"] == 1.0
    assert result.metrics["citation_accuracy"] < 1.0


def test_regression_report_contains_scores_only(tmp_path: Path) -> None:
    output = tmp_path / "latest_legal_eval.json"
    LegalEvaluationRunner(BaselineFileAgentAdapter(BASELINE_PATH)).run(GOLD_PATH, output)
    payload = json.loads(output.read_text(encoding="utf-8"))

    assert set(payload) == {"version", "cases", "metrics", "results"}
    assert payload["version"] == "v0.4-baseline"
    assert not ({
        "question", "contract_file", "contract_content", "quote", "prompt",
        "model_response", "jwt", "api_key", "user_id"
    } & all_keys(payload))
