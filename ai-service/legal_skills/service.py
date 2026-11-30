"""Standalone service for explicitly registered deterministic Skill executors."""

from __future__ import annotations

from legal_skills.models import (
    ContractEvidenceFragment,
    LegalEvidenceFragment,
    SkillExecutionContext,
    SkillResult,
)
from legal_skills.executors import register_builtin_executors
from legal_skills.loader import load_skills
from legal_skills.registry import LegalSkillRegistry


class LegalSkillExecutionService:
    def __init__(self, registry: LegalSkillRegistry) -> None:
        self._registry = registry

    def execute(
        self,
        skill_id: str,
        *,
        contract_evidence: tuple[ContractEvidenceFragment, ...],
        legal_evidence: tuple[LegalEvidenceFragment, ...] = (),
    ) -> SkillResult:
        skill = self._registry.get_skill(skill_id)
        if skill is None:
            raise LookupError(f"legal skill is not registered: {skill_id}")
        executor = self._registry.create_executor(skill_id)
        return executor.execute(
            SkillExecutionContext(
                skill=skill,
                contract_evidence=contract_evidence,
                legal_evidence=legal_evidence,
            )
        )



def build_default_execution_service() -> LegalSkillExecutionService:
    # Load only validated local templates and explicit executor mappings.
    registry = LegalSkillRegistry()
    for skill in load_skills():
        registry.register(skill)
    register_builtin_executors(registry)
    return LegalSkillExecutionService(registry)
