"""Legal Skill Layer public API and built-in skill registration."""

from app.skill.base import LegalSkill
from app.skill.contract_review import ContractReviewSkill, contract_review_skill
from app.skill.executor import SkillExecutionResult, SkillExecutor
from app.skill.loader import SkillDefinitionLoadError, load_skill_definition
from app.skill.models import SkillDefinition
from app.skill.registry import (
    get_skill,
    get_skill_definition,
    get_skill_executor,
    register_skill,
    register_skill_executor,
)

__all__ = [
    "ContractReviewSkill",
    "LegalSkill",
    "SkillDefinition",
    "SkillDefinitionLoadError",
    "SkillExecutionResult",
    "SkillExecutor",
    "contract_review_skill",
    "get_skill",
    "get_skill_definition",
    "get_skill_executor",
    "load_skill_definition",
    "register_skill",
    "register_skill_executor",
]

