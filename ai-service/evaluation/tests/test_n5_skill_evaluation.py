from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import sys

import pytest


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
AI_SERVICE_ROOT = REPOSITORY_ROOT / "ai-service"
for import_root in (REPOSITORY_ROOT, AI_SERVICE_ROOT):
    if str(import_root) not in sys.path:
        sys.path.insert(0, str(import_root))

from evaluation.skill_evaluator import (
    SkillEvaluator,
    load_sample_fixtures,
    run_skill_benchmark,
)
from evaluation.skill_models import (
    SkillEvaluationError,
    SkillEvidenceReference,
    SkillGoldCase,
    load_skill_gold_cases,
)


CASE_DIRECTORY = REPOSITORY_ROOT / "evaluation" / "datasets" / "skills"


class WrongSkillSelector:
    async def select(self, state: object) -> dict[str, object]:
        return {"selected_skill": "renewal_review"}


def test_skill_dataset_loads_three_sample_only_cases() -> None:
    cases = load_skill_gold_cases(CASE_DIRECTORY)

    assert [case.skill_id for case in cases] == [
        "breach_review",
        "payment_review",
        "renewal_review",
    ]
    assert all(case.sample_only for case in cases)
    assert all(case.input_evidence for case in cases)


@pytest.mark.parametrize(
    ("skill_id", "expected_risk_count"),
    [
        ("payment_review", 4),
        ("renewal_review", 3),
        ("breach_review", 2),
    ],
)
def test_skill_cases_evaluate_deterministically(
    skill_id: str,
    expected_risk_count: int,
) -> None:
    case = next(
        item
        for item in load_skill_gold_cases(CASE_DIRECTORY)
        if item.skill_id == skill_id
    )
    result = SkillEvaluator().evaluate_case(
        case,
        fixtures=load_sample_fixtures(CASE_DIRECTORY),
    )

    assert result.selected_skill == skill_id
    assert result.skill_selection_score == 1
    assert result.risk_detection_score == 1
    assert result.evidence_binding_score == 1
    assert result.overall_skill_score == 1.0
    assert result.status == "passed"
    assert expected_risk_count > 0


def test_unknown_gold_skill_is_rejected() -> None:
    payload = {
        "case_id": "invalid-skill",
        "skill_id": "unknown_review",
        "selection_question": "审查合同",
        "review_scope": "payment",
        "input_evidence": [
            {"fixture_id": "payment-term-fixture", "evidence_id": "E1"}
        ],
        "expected_risk_types": ["payment_terms"],
        "expected_evidence_ids": ["E1"],
        "sample_only": True,
    }

    with pytest.raises(SkillEvaluationError, match="not supported"):
        SkillGoldCase.from_dict(payload)


def test_wrong_selected_skill_is_not_scored_as_pass() -> None:
    case = next(
        item
        for item in load_skill_gold_cases(CASE_DIRECTORY)
        if item.skill_id == "payment_review"
    )
    result = SkillEvaluator(selector=WrongSkillSelector()).evaluate_case(
        case,
        fixtures=load_sample_fixtures(CASE_DIRECTORY),
    )

    assert result.selected_skill == "renewal_review"
    assert result.skill_selection_score == 0
    assert result.status == "wrong_skill"


def test_unregistered_evidence_fixture_fails_closed() -> None:
    case = next(
        item
        for item in load_skill_gold_cases(CASE_DIRECTORY)
        if item.skill_id == "payment_review"
    )
    invalid_case = replace(
        case,
        input_evidence=(
            SkillEvidenceReference(
                fixture_id="not-registered",
                evidence_id="E1",
            ),
        ),
    )

    with pytest.raises(SkillEvaluationError, match="not registered"):
        SkillEvaluator().evaluate_case(
            invalid_case,
            fixtures=load_sample_fixtures(CASE_DIRECTORY),
        )


def test_skill_report_contains_only_safe_scores(tmp_path: Path) -> None:
    output = tmp_path / "latest_skill.json"

    report = run_skill_benchmark(CASE_DIRECTORY, output)
    payload = output.read_text(encoding="utf-8")

    assert report.total_cases == 3
    assert report.summary["overall_skill_score"] == 1.0
    assert "quote" not in payload
    assert "selection_question" not in payload
    assert "甲方" not in payload
