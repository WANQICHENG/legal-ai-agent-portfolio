"""Strict, content-free result models for deterministic Legal Skill benchmarks."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any


class SkillEvaluationError(ValueError):
    """Raised when a sample-only Skill benchmark cannot be evaluated safely."""


_SUPPORTED_SKILLS = frozenset({"payment_review", "renewal_review", "breach_review"})
_REVIEW_SCOPES = frozenset({"payment", "renewal", "liability"})


def _text(payload: dict[str, Any], field: str) -> str:
    value = payload.get(field)
    if not isinstance(value, str) or not value.strip():
        raise SkillEvaluationError(f"{field} must be a non-blank string")
    return value.strip()


def _string_tuple(payload: dict[str, Any], field: str) -> tuple[str, ...]:
    value = payload.get(field)
    if not isinstance(value, list) or not value:
        raise SkillEvaluationError(f"{field} must be a non-empty string list")
    if any(not isinstance(item, str) or not item.strip() for item in value):
        raise SkillEvaluationError(f"{field} must contain non-blank strings")
    values = tuple(item.strip() for item in value)
    if len(values) != len(set(values)):
        raise SkillEvaluationError(f"{field} must not contain duplicates")
    return values


@dataclass(frozen=True)
class SkillEvidenceReference:
    fixture_id: str
    evidence_id: str


@dataclass(frozen=True)
class SkillGoldCase:
    case_id: str
    skill_id: str
    selection_question: str
    review_scope: str
    input_evidence: tuple[SkillEvidenceReference, ...]
    expected_risk_types: tuple[str, ...]
    expected_evidence_ids: tuple[str, ...]
    sample_only: bool

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "SkillGoldCase":
        skill_id = _text(payload, "skill_id")
        if skill_id not in _SUPPORTED_SKILLS:
            raise SkillEvaluationError("skill_id is not supported by N5.4")
        scope = _text(payload, "review_scope")
        if scope not in _REVIEW_SCOPES:
            raise SkillEvaluationError("review_scope is not supported by N5.4")
        if payload.get("sample_only") is not True:
            raise SkillEvaluationError("Skill benchmark cases must be sample_only")
        raw_evidence = payload.get("input_evidence")
        if not isinstance(raw_evidence, list) or not raw_evidence:
            raise SkillEvaluationError("input_evidence must be a non-empty list")
        references: list[SkillEvidenceReference] = []
        for item in raw_evidence:
            if not isinstance(item, dict):
                raise SkillEvaluationError("input_evidence entries must be objects")
            fixture_id = _text(item, "fixture_id")
            evidence_id = _text(item, "evidence_id")
            if not evidence_id.startswith("E"):
                raise SkillEvaluationError("input evidence_id must be a contract E identifier")
            references.append(SkillEvidenceReference(fixture_id, evidence_id))
        if len(references) != len({(item.fixture_id, item.evidence_id) for item in references}):
            raise SkillEvaluationError("input_evidence must not contain duplicates")
        return cls(
            case_id=_text(payload, "case_id"),
            skill_id=skill_id,
            selection_question=_text(payload, "selection_question"),
            review_scope=scope,
            input_evidence=tuple(references),
            expected_risk_types=_string_tuple(payload, "expected_risk_types"),
            expected_evidence_ids=_string_tuple(payload, "expected_evidence_ids"),
            sample_only=True,
        )


@dataclass(frozen=True)
class SkillEvaluationResult:
    case_id: str
    skill_id: str
    selected_skill: str | None
    skill_selection_score: int
    risk_detection_score: int
    evidence_binding_score: int
    overall_skill_score: float
    status: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class SkillBenchmarkReport:
    created_at: str
    total_cases: int
    results: tuple[SkillEvaluationResult, ...]
    summary: dict[str, float]

    @classmethod
    def create(cls, results: tuple[SkillEvaluationResult, ...]) -> "SkillBenchmarkReport":
        if not results:
            raise SkillEvaluationError("Skill benchmark requires at least one case")
        total = len(results)
        return cls(
            created_at=datetime.now(timezone.utc).isoformat(),
            total_cases=total,
            results=results,
            summary={
                "skill_selection_accuracy": sum(item.skill_selection_score for item in results) / total,
                "risk_detection_accuracy": sum(item.risk_detection_score for item in results) / total,
                "evidence_binding_accuracy": sum(item.evidence_binding_score for item in results) / total,
                "overall_skill_score": sum(item.overall_skill_score for item in results) / total,
            },
        )

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def load_skill_gold_cases(directory: Path) -> tuple[SkillGoldCase, ...]:
    if not directory.is_dir():
        raise SkillEvaluationError("Skill case directory does not exist")
    paths = sorted(path for path in directory.glob("*.json") if path.name != "fixtures.json")
    if not paths:
        raise SkillEvaluationError("Skill case directory contains no case JSON")
    cases: list[SkillGoldCase] = []
    for path in paths:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise SkillEvaluationError(f"cannot read Skill case {path.name}") from exc
        if not isinstance(payload, dict):
            raise SkillEvaluationError(f"Skill case {path.name} must be an object")
        cases.append(SkillGoldCase.from_dict(payload))
    if len({case.case_id for case in cases}) != len(cases):
        raise SkillEvaluationError("Skill case_id values must be unique")
    return tuple(cases)
