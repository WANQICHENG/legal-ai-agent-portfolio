from __future__ import annotations

import pytest

from legal_skills.loader import DATASETS_ROOT, load_skills
from legal_skills.registry import (
    DuplicateLegalSkillError,
    LegalSkillRegistry,
)


def test_registry_load_and_list_are_deterministic() -> None:
    registry = LegalSkillRegistry()
    for skill in reversed(load_skills()):
        registry.register(skill)

    listed = registry.list_skills()

    assert [skill.skill_id for skill in listed] == [
        "breach_review",
        "payment_review",
        "renewal_review",
    ]
    assert registry.get_skill("payment_review") is not None
    assert registry.get_skill("missing") is None


def test_registry_load_skill_from_path_and_exposes_metadata() -> None:
    registry = LegalSkillRegistry()

    loaded = registry.load_skill(DATASETS_ROOT / "payment_review.json")

    assert loaded.skill_id == "payment_review"
    assert registry.metadata() == (
        {
            "skill_id": "payment_review",
            "name": "付款条款审查",
            "category": "payment",
            "version": "1.0",
            "status": "active",
        },
    )


def test_duplicate_skill_id_is_rejected_without_mutation() -> None:
    registry = LegalSkillRegistry()
    skill = registry.load_skill(DATASETS_ROOT / "payment_review.json")

    with pytest.raises(
        DuplicateLegalSkillError,
        match="duplicate legal skill_id: payment_review",
    ):
        registry.register(skill)

    assert registry.list_skills() == (skill,)
