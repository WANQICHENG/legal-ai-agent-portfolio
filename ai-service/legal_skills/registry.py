"""In-memory registry for validated, declarative Legal Skill metadata."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from .loader import load_skill as load_skill_file
from .models import LegalSkill
from .validator import validate_skill

if TYPE_CHECKING:
    from .executors.base import BaseSkillExecutor


class DuplicateLegalSkillError(ValueError):
    """Raised when a skill_id is registered more than once."""


class DuplicateLegalSkillExecutorError(ValueError):
    """Raised when an executor mapping already exists."""


class LegalSkillExecutorNotFoundError(LookupError):
    """Raised when a registered Skill has no executor mapping."""


class LegalSkillRegistry:
    def __init__(self) -> None:
        self._skills: dict[str, LegalSkill] = {}
        self._executor_types: dict[str, type[BaseSkillExecutor]] = {}

    def register(self, skill: LegalSkill) -> LegalSkill:
        validated = validate_skill(skill)
        if validated.skill_id in self._skills:
            raise DuplicateLegalSkillError(
                f"duplicate legal skill_id: {validated.skill_id}"
            )
        self._skills[validated.skill_id] = validated
        return validated

    def load_skill(self, path: str | Path) -> LegalSkill:
        return self.register(load_skill_file(path))

    def register_executor(
        self,
        skill_id: str,
        executor_type: type[BaseSkillExecutor],
    ) -> type[BaseSkillExecutor]:
        from .executors.base import BaseSkillExecutor

        if skill_id not in self._skills:
            raise LookupError(
                f"cannot bind executor for unregistered skill: {skill_id}"
            )
        if not isinstance(executor_type, type) or not issubclass(
            executor_type,
            BaseSkillExecutor,
        ):
            raise TypeError("executor_type must extend BaseSkillExecutor")
        if skill_id in self._executor_types:
            raise DuplicateLegalSkillExecutorError(
                f"duplicate executor mapping for legal skill: {skill_id}"
            )
        if executor_type.skill_id != skill_id:
            raise ValueError(
                "executor skill_id does not match registered skill"
            )
        self._executor_types[skill_id] = executor_type
        return executor_type

    def get_executor_type(
        self,
        skill_id: str,
    ) -> type[BaseSkillExecutor] | None:
        return self._executor_types.get(skill_id)

    def create_executor(self, skill_id: str) -> BaseSkillExecutor:
        executor_type = self.get_executor_type(skill_id)
        if executor_type is None:
            raise LegalSkillExecutorNotFoundError(
                f"no executor registered for legal skill: {skill_id}"
            )
        return executor_type()

    def list_skills(self) -> tuple[LegalSkill, ...]:
        return tuple(self._skills[key] for key in sorted(self._skills))

    def get_skill(self, skill_id: str) -> LegalSkill | None:
        return self._skills.get(skill_id)

    def metadata(self) -> tuple[dict[str, str], ...]:
        return tuple(
            {
                "skill_id": skill.skill_id,
                "name": skill.name,
                "category": skill.category,
                "version": skill.version,
                "status": skill.status,
            }
            for skill in self.list_skills()
        )
