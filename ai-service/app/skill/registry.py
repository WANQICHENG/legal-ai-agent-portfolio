"""Registry for executable skills, definitions, and executor bindings."""

from typing import Any, overload

from app.skill.base import LegalSkill
from app.skill.models import SkillDefinition


_skills: dict[str, LegalSkill] = {}
_definitions: dict[str, SkillDefinition] = {}
_executors: dict[str, type[Any]] = {}


@overload
def register_skill(skill: LegalSkill) -> LegalSkill: ...


@overload
def register_skill(skill: SkillDefinition) -> SkillDefinition: ...


def register_skill(
    skill: LegalSkill | SkillDefinition,
) -> LegalSkill | SkillDefinition:
    """Register an executable skill or a declarative Markdown definition."""
    if isinstance(skill, LegalSkill):
        registry = _skills
        kind = "Skill"
    elif isinstance(skill, SkillDefinition):
        registry = _definitions
        kind = "Skill definition"
    else:
        raise TypeError("skill must be LegalSkill or SkillDefinition")

    if not skill.name.strip():
        raise ValueError("skill name must not be blank")
    if skill.name in registry:
        raise ValueError(f"{kind} already registered: {skill.name}")

    registry[skill.name] = skill
    return skill


def get_skill(name: str) -> LegalSkill | SkillDefinition | None:
    """Return an executable skill first, then a definition if one exists."""
    return _skills.get(name) or _definitions.get(name)


def get_skill_definition(name: str) -> SkillDefinition | None:
    return _definitions.get(name)


def register_skill_executor(
    skill_name: str,
    executor_type: type[Any],
) -> type[Any]:
    """Bind one registered Skill Definition name to an executor type."""
    if not skill_name.strip():
        raise ValueError("skill name must not be blank")
    if skill_name in _executors:
        raise ValueError(f"Skill executor already registered: {skill_name}")
    _executors[skill_name] = executor_type
    return executor_type


def get_skill_executor(skill_name: str) -> type[Any] | None:
    return _executors.get(skill_name)

