"""Pure data models for declarative Legal Skill templates."""

from __future__ import annotations

import re
from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Literal


@dataclass(frozen=True, slots=True)
class LegalSkill:
    skill_id: str
    name: str
    description: str
    category: str
    version: str
    status: str
    risk_dimensions: tuple[str, ...]
    analysis_steps: tuple[str, ...]
    required_evidence: tuple[str, ...]
    output_schema: dict[str, Any]
    sample_only: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "skill_id": self.skill_id,
            "name": self.name,
            "description": self.description,
            "category": self.category,
            "version": self.version,
            "status": self.status,
            "risk_dimensions": list(self.risk_dimensions),
            "analysis_steps": list(self.analysis_steps),
            "required_evidence": list(self.required_evidence),
            "output_schema": deepcopy(self.output_schema),
            "sample_only": self.sample_only,
        }


class SkillExecutionValidationError(ValueError):
    """Raised when an isolated Skill execution model is invalid."""


@dataclass(frozen=True, slots=True)
class ContractEvidenceFragment:
    evidence_id: str
    quote: str

    def __post_init__(self) -> None:
        if re.fullmatch(r"E[1-9][0-9]*", self.evidence_id) is None:
            raise SkillExecutionValidationError(
                "contract evidence_id must be an existing E identifier"
            )
        if not self.quote.strip():
            raise SkillExecutionValidationError(
                "contract evidence quote must not be blank"
            )


@dataclass(frozen=True, slots=True)
class LegalEvidenceFragment:
    evidence_id: str
    law_name: str
    article_number: str
    content: str

    def __post_init__(self) -> None:
        if re.fullmatch(r"L[1-9][0-9]*", self.evidence_id) is None:
            raise SkillExecutionValidationError(
                "legal evidence_id must be an existing L identifier"
            )
        for field in ("law_name", "article_number", "content"):
            if not getattr(self, field).strip():
                raise SkillExecutionValidationError(
                    f"legal evidence {field} must not be blank"
                )


@dataclass(frozen=True, slots=True)
class SkillExecutionContext:
    skill: LegalSkill
    contract_evidence: tuple[ContractEvidenceFragment, ...]
    legal_evidence: tuple[LegalEvidenceFragment, ...] = ()

    def __post_init__(self) -> None:
        _reject_duplicate_ids(
            [item.evidence_id for item in self.contract_evidence],
            "contract evidence",
        )
        _reject_duplicate_ids(
            [item.evidence_id for item in self.legal_evidence],
            "legal evidence",
        )


@dataclass(frozen=True, slots=True)
class SkillRiskItem:
    risk_category: str
    description: str
    evidence_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.risk_category.strip() or not self.description.strip():
            raise SkillExecutionValidationError(
                "skill risk category and description must not be blank"
            )
        if not self.evidence_ids:
            raise SkillExecutionValidationError(
                "skill risk item must bind evidence"
            )
        if len(self.evidence_ids) != len(set(self.evidence_ids)):
            raise SkillExecutionValidationError(
                "skill risk evidence_ids must not contain duplicates"
            )


@dataclass(frozen=True, slots=True)
class SkillResult:
    skill_id: str
    risk_items: tuple[SkillRiskItem, ...]
    required_evidence: tuple[str, ...]
    confidence: float
    status: Literal["completed", "insufficient_evidence"]

    def __post_init__(self) -> None:
        if not self.skill_id.strip():
            raise SkillExecutionValidationError(
                "skill result skill_id must not be blank"
            )
        if not 0.0 <= self.confidence <= 1.0:
            raise SkillExecutionValidationError(
                "skill result confidence must be between 0 and 1"
            )
        if not self.required_evidence:
            raise SkillExecutionValidationError(
                "skill result required_evidence must not be empty"
            )


def _reject_duplicate_ids(values: list[str], label: str) -> None:
    if len(values) != len(set(values)):
        raise SkillExecutionValidationError(
            f"{label} IDs must not contain duplicates"
        )
