"""Declarative and deterministic Legal Skill framework."""

from .loader import load_skill, load_skills
from .models import (
    ContractEvidenceFragment,
    LegalEvidenceFragment,
    LegalSkill,
    SkillExecutionContext,
    SkillExecutionValidationError,
    SkillResult,
    SkillRiskItem,
)
from .registry import LegalSkillRegistry
from .service import LegalSkillExecutionService
from .validator import LegalSkillValidationError, validate_skill

__all__ = [
    "ContractEvidenceFragment",
    "LegalEvidenceFragment",
    "LegalSkill",
    "LegalSkillExecutionService",
    "LegalSkillRegistry",
    "LegalSkillValidationError",
    "SkillExecutionContext",
    "SkillExecutionValidationError",
    "SkillResult",
    "SkillRiskItem",
    "load_skill",
    "load_skills",
    "validate_skill",
]
