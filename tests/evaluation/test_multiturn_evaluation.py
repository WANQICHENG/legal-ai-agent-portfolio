from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path

import jsonschema
import pytest

from evaluation.multiturn_evaluation import (
    MultiTurnEvaluationError,
    load_multiturn_cases,
    run_multiturn_evaluation,
    sanitize_report_payload,
)


ROOT = Path(__file__).resolve().parents[2]
DATASET = ROOT / "evaluation" / "datasets" / "legal_agent" / "multi_turn_cases.json"
BASELINE = ROOT / "evaluation" / "datasets" / "legal_agent" / "multi_turn_baseline.json"
SCHEMA = ROOT / "evaluation" / "schemas" / "multiturn_case_schema.json"


def _read(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write(path: Path, value: object) -> Path:
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    return path


def test_dataset_loading_and_conversation_gold_shape() -> None:
    version, cases = load_multiturn_cases(DATASET)

    assert version == "p4.6-v1"
    assert len(cases) == 6
    assert all(case.skill_id and case.skill_version and case.document_type for case in cases)
    assert all(len(case.turns) >= 2 for case in cases)


def test_dataset_validates_against_json_schema() -> None:
    jsonschema.Draft202012Validator(_read(SCHEMA)).validate(_read(DATASET))


def test_dataset_rejects_non_sample_input(tmp_path: Path) -> None:
    payload = _read(DATASET)
    payload["sample_only"] = False

    with pytest.raises(MultiTurnEvaluationError, match="sample_only"):
        load_multiturn_cases(_write(tmp_path / "invalid.json", payload))


def test_baseline_metric_calculation_and_replay(tmp_path: Path) -> None:
    output = tmp_path / "report.json"
    report = run_multiturn_evaluation(DATASET, BASELINE, output)

    assert report.cases == 6
    assert report.failures == ()
    assert report.metrics == {
        "finding_retention_accuracy": 1.0,
        "finding_consistency_score": 1.0,
        "memory_hallucination_rate": 0.0,
        "cross_conversation_isolation": 1.0,
        "approval_transition_accuracy": 1.0,
        "citation_continuity": 1.0,
        "replay_consistency": 1.0,
    }
    assert report.hitl_preparation["unauthorized_continue_rate"] == 0.0
    assert output.is_file()


def test_memory_isolation_scoring_detects_foreign_finding(tmp_path: Path) -> None:
    baseline = _read(BASELINE)
    runs = baseline["runs"]
    isolation = runs["multiturn-memory-isolation-001"]
    isolation["turns"][1]["actual_state"]["recalled_finding_ids"] = ["F-A-PAY-001"]
    path = _write(tmp_path / "isolation-failure.json", baseline)

    report = run_multiturn_evaluation(DATASET, path)

    assert report.metrics["cross_conversation_isolation"] < 1.0
    assert report.metrics["memory_hallucination_rate"] > 0.0
    assert any(failure.code == "FOREIGN_FINDING" for failure in report.failures)


def test_approval_transition_scoring_detects_unauthorized_continue(tmp_path: Path) -> None:
    baseline = _read(BASELINE)
    approval = baseline["runs"]["multiturn-approval-state-001"]
    approval["turns"][1]["action"] = "CONTINUE"
    path = _write(tmp_path / "approval-failure.json", baseline)

    report = run_multiturn_evaluation(DATASET, path)

    assert report.metrics["approval_transition_accuracy"] < 1.0
    assert report.hitl_preparation["unauthorized_continue_rate"] > 0.0
    assert any(failure.code == "TRANSITION_MISMATCH" for failure in report.failures)


def test_replay_consistency_detects_different_observation(tmp_path: Path) -> None:
    baseline = _read(BASELINE)
    fixture = baseline["runs"]["multiturn-memory-hallucination-001"]
    first = {"run_id": "one", "turns": deepcopy(fixture["turns"])}
    second = {"run_id": "two", "turns": deepcopy(fixture["turns"])}
    second["turns"][1]["action"] = "INCONSISTENT"
    baseline["runs"]["multiturn-memory-hallucination-001"] = [first, second]
    path = _write(tmp_path / "replay-failure.json", baseline)

    report = run_multiturn_evaluation(DATASET, path)

    assert report.metrics["replay_consistency"] < 1.0
    assert any(failure.code == "RUN_MISMATCH" for failure in report.failures)


def test_report_security_filter_removes_raw_content_recursively(tmp_path: Path) -> None:
    unsafe = {
        "case_id": "safe-id",
        "message": "synthetic message",
        "nested": {
            "contract_text": "not reportable",
            "prompt": "not reportable",
            "chain_of_thought": "not reportable",
            "raw_llm_output": "not reportable",
            "metric": 1.0,
        },
    }

    sanitized = sanitize_report_payload(unsafe)
    serialized = json.dumps(sanitized)

    assert sanitized == {"case_id": "safe-id", "nested": {"metric": 1.0}}
    for prohibited in ("message", "contract_text", "prompt", "chain_of_thought", "raw_llm_output"):
        assert prohibited not in serialized

    output = tmp_path / "secure-report.json"
    run_multiturn_evaluation(DATASET, BASELINE, output)
    report_text = output.read_text(encoding="utf-8")
    assert "请分析" not in report_text
    assert "contract_text" not in report_text
    assert "prompt" not in report_text.casefold()
