"""In-memory registry for versioned scene-level Skill definitions."""

from __future__ import annotations

from .scene_definition import SkillDefinition, SkillStatus


class DuplicateSkillDefinitionError(ValueError):
    """Raised when the same Skill ID and version are registered twice."""


class SkillVersionUnavailableError(LookupError):
    """Raised when a Skill version is not ACTIVE for a future new run."""


class SkillRegistry:
    """Stores metadata only; it cannot execute Skills, Agents, or LLMs."""

    def __init__(self) -> None:
        self._skills: dict[tuple[str, str], SkillDefinition] = {}

    def register(self, skill: SkillDefinition) -> SkillDefinition:
        if not isinstance(skill, SkillDefinition):
            raise TypeError("skill must be a SkillDefinition")
        key = (skill.skill_id, skill.version)
        if key in self._skills:
            raise DuplicateSkillDefinitionError(
                f"duplicate Skill definition: {skill.skill_id}@{skill.version}"
            )
        self._skills[key] = skill
        return skill

    def get(self, skill_id: str, version: str) -> SkillDefinition | None:
        return self._skills.get((skill_id, version))

    def list(self) -> tuple[SkillDefinition, ...]:
        return tuple(self._skills[key] for key in sorted(self._skills))

    def exists(self, skill_id: str, version: str | None = None) -> bool:
        if version is not None:
            return (skill_id, version) in self._skills
        return any(key[0] == skill_id for key in self._skills)

    def get_for_new_run(self, skill_id: str, version: str) -> SkillDefinition:
        skill = self.get(skill_id, version)
        if skill is None or skill.status is not SkillStatus.ACTIVE:
            raise SkillVersionUnavailableError(
                f"Skill version is not ACTIVE: {skill_id}@{version}"
            )
        return skill
