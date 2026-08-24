from __future__ import annotations

import json
from pathlib import Path

import pytest

from legal_skills.loader import (
    DATASETS_ROOT,
    LegalSkillLoadError,
    load_skill,
    load_skills,
)
from legal_skills.validator import LegalSkillValidationError


def test_all_sample_skills_can_be_parsed() -> None:
    skills = load_skills()

    assert {skill.skill_id for skill in skills} == {
        "payment_review",
        "renewal_review",
        "breach_review",
    }
    assert all(skill.sample_only for skill in skills)
    assert all(skill.risk_dimensions for skill in skills)
    assert all(skill.required_evidence for skill in skills)


@pytest.mark.parametrize(
    ("filename", "skill_id", "category"),
    [
        ("payment_review.json", "payment_review", "payment"),
        ("renewal_review.json", "renewal_review", "renewal"),
        ("breach_review.json", "breach_review", "breach"),
    ],
)
def test_each_sample_skill_loads(
    filename: str,
    skill_id: str,
    category: str,
) -> None:
    skill = load_skill(DATASETS_ROOT / filename)

    assert skill.skill_id == skill_id
    assert skill.category == category
    assert skill.version == "1.0"


def test_malformed_json_fails_without_repair(tmp_path: Path) -> None:
    path = tmp_path / "invalid.json"
    path.write_text('{"skill_id":', encoding="utf-8")

    with pytest.raises(LegalSkillLoadError, match="invalid JSON"):
        load_skill(path)


def test_invalid_skill_payload_propagates_validation_error(
    tmp_path: Path,
) -> None:
    source = json.loads(
        (DATASETS_ROOT / "payment_review.json").read_text(encoding="utf-8")
    )
    source["status"] = "draft"
    path = tmp_path / "invalid-skill.json"
    path.write_text(json.dumps(source, ensure_ascii=False), encoding="utf-8")

    with pytest.raises(LegalSkillValidationError, match="status must be"):
        load_skill(path)


def test_non_json_path_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "skill.txt"
    path.write_text("not json", encoding="utf-8")

    with pytest.raises(LegalSkillLoadError, match="must use .json"):
        load_skill(path)
