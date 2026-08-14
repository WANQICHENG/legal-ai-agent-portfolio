"""Load and bind the first executable external Legal Skill."""

from pathlib import Path

from app.skill.executors.contract_review_executor import ContractReviewExecutor
from app.skill.loader import load_skill_definition
from app.skill.models import SkillDefinition
from app.skill.registry import (
    get_skill_definition,
    get_skill_executor,
    register_skill,
    register_skill_executor,
)


CONTRACT_REVIEW_SKILL_NAME = "commercial-legal.review"
CONTRACT_REVIEW_DEFINITION_PATH = (
    Path(__file__).parents[1]
    / "skill_definitions"
    / "claude_for_legal_zh"
    / "commercial-legal__review.md"
)


def ensure_contract_review_skill() -> SkillDefinition:
    definition = get_skill_definition(CONTRACT_REVIEW_SKILL_NAME)
    if definition is None:
        definition = load_skill_definition(CONTRACT_REVIEW_DEFINITION_PATH)
        register_skill(definition)
    if get_skill_executor(CONTRACT_REVIEW_SKILL_NAME) is None:
        register_skill_executor(
            CONTRACT_REVIEW_SKILL_NAME,
            ContractReviewExecutor,
        )
    return definition

