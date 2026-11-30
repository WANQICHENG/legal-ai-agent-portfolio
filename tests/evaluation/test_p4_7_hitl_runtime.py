from __future__ import annotations

import json
from pathlib import Path

from evaluation.multiturn_evaluation import run_multiturn_evaluation


ROOT = Path(__file__).resolve().parents[2]
DATASET = ROOT / "evaluation" / "datasets" / "legal_agent" / "multi_turn_cases.json"
BASELINE = ROOT / "evaluation" / "datasets" / "legal_agent" / "multi_turn_baseline.json"


def test_hitl_acceptance_metrics_reuse_unchanged_p4_6_gold() -> None:
    report = run_multiturn_evaluation(DATASET, BASELINE)

    assert report.metrics["approval_transition_accuracy"] == 1.0
    assert report.hitl_preparation["unauthorized_continue_rate"] == 0.0
    assert report.hitl_preparation["approval_decision_persistence"] == 1.0
    assert report.hitl_preparation["replay_safety"] == 1.0


def test_hitl_report_excludes_decision_comment_and_hidden_runtime_data(
    tmp_path: Path,
) -> None:
    output = tmp_path / "hitl-report.json"
    run_multiturn_evaluation(DATASET, BASELINE, output)
    serialized = json.dumps(
        json.loads(output.read_text(encoding="utf-8"))
    ).casefold()

    for forbidden in (
        "comment",
        "prompt",
        "chain_of_thought",
        "raw_llm_output",
        "agent_state",
    ):
        assert forbidden not in serialized
