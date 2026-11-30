"""Strict models for the external P1 legal Agent evaluation layer."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any, Mapping


class LegalEvaluationError(ValueError):
    """Raised when a P1 dataset or evaluation observation is invalid."""


_ALLOWED_SEVERITIES = frozenset({"low", "medium", "high", "critical", "unknown"})


def _text(payload: Mapping[str, Any], field: str) -> str:
    value = payload.get(field)
    if not isinstance(value, str) or not value.strip():
        raise LegalEvaluationError(f"{field} must be a non-blank string")
    return value.strip()


def _strings(payload: Mapping[str, Any], field: str) -> tuple[str, ...]:
    value = payload.get(field)
    if not isinstance(value, list) or not value:
        raise LegalEvaluationError(f"{field} must be a non-empty string list")
    if any(not isinstance(item, str) or not item.strip() for item in value):
        raise LegalEvaluationError(f"{field} must contain non-blank strings")
    return tuple(item.strip() for item in value)


@dataclass(frozen=True)
class ExpectedEvidence:
    page: int
    chunk_index: int | None = None

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> "ExpectedEvidence":
        page = payload.get("page")
        chunk_index = payload.get("chunk_index")
        if not isinstance(page, int) or isinstance(page, bool) or page <= 0:
            raise LegalEvaluationError("expected evidence page must be a positive integer")
        if chunk_index is not None and (
            not isinstance(chunk_index, int)
            or isinstance(chunk_index, bool)
            or chunk_index < 0
        ):
            raise LegalEvaluationError("expected evidence chunk_index must be non-negative")
        return cls(page, chunk_index)


@dataclass(frozen=True)
class ExpectedRisk:
    category: str
    severity: str
    keywords: tuple[str, ...]
    expected_evidence: tuple[ExpectedEvidence, ...]
    legal_reference: tuple[str, ...]

    @classmethod
    def from_dict(
        cls,
        payload: Mapping[str, Any],
        *,
        default_evidence: tuple[ExpectedEvidence, ...],
        default_legal_reference: tuple[str, ...],
    ) -> "ExpectedRisk":
        severity = _text(payload, "severity").casefold()
        if severity not in _ALLOWED_SEVERITIES:
            raise LegalEvaluationError("expected risk severity is invalid")
        raw_evidence = payload.get("expected_evidence")
        raw_legal = payload.get("legal_reference")
        return cls(
            category=_text(payload, "category").casefold(),
            severity=severity,
            keywords=_strings(payload, "keywords"),
            expected_evidence=(
                _parse_evidence(raw_evidence)
                if raw_evidence is not None
                else default_evidence
            ),
            legal_reference=(
                _parse_strings(raw_legal, "legal_reference")
                if raw_legal is not None
                else default_legal_reference
            ),
        )


@dataclass(frozen=True)
class GoldQuestion:
    question: str
    expected_risks: tuple[ExpectedRisk, ...]

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> "GoldQuestion":
        default_evidence = _parse_evidence(payload.get("expected_evidence"))
        default_legal = _parse_strings(
            payload.get("expected_legal_reference"),
            "expected_legal_reference",
        )
        raw_risks = payload.get("expected_risks")
        if not isinstance(raw_risks, list) or not raw_risks:
            raise LegalEvaluationError("expected_risks must be a non-empty list")
        if any(not isinstance(item, dict) for item in raw_risks):
            raise LegalEvaluationError("expected_risks entries must be objects")
        return cls(
            question=_text(payload, "question"),
            expected_risks=tuple(
                ExpectedRisk.from_dict(
                    item,
                    default_evidence=default_evidence,
                    default_legal_reference=default_legal,
                )
                for item in raw_risks
            ),
        )


@dataclass(frozen=True)
class GoldCase:
    case_id: str
    contract_type: str
    description: str
    contract_file: str
    questions: tuple[GoldQuestion, ...]

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> "GoldCase":
        raw_questions = payload.get("questions")
        if not isinstance(raw_questions, list) or not raw_questions:
            raise LegalEvaluationError("questions must be a non-empty list")
        if any(not isinstance(item, dict) for item in raw_questions):
            raise LegalEvaluationError("questions entries must be objects")
        return cls(
            case_id=_text(payload, "case_id"),
            contract_type=_text(payload, "contract_type").casefold(),
            description=_text(payload, "description"),
            contract_file=_text(payload, "contract_file"),
            questions=tuple(GoldQuestion.from_dict(item) for item in raw_questions),
        )


@dataclass(frozen=True)
class LegalGoldDataset:
    version: str
    sample_only: bool
    cases: tuple[GoldCase, ...]

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> "LegalGoldDataset":
        if payload.get("sample_only") is not True:
            raise LegalEvaluationError("legal Agent dataset must be sample_only")
        raw_cases = payload.get("cases")
        if not isinstance(raw_cases, list) or len(raw_cases) < 6:
            raise LegalEvaluationError("legal Agent dataset requires at least 6 cases")
        if any(not isinstance(item, dict) for item in raw_cases):
            raise LegalEvaluationError("cases entries must be objects")
        cases = tuple(GoldCase.from_dict(item) for item in raw_cases)
        case_ids = [case.case_id for case in cases]
        if len(case_ids) != len(set(case_ids)):
            raise LegalEvaluationError("case_id values must be unique")
        return cls(_text(payload, "version"), True, cases)


@dataclass(frozen=True)
class EvaluationResult:
    case_id: str
    status: str
    metrics: dict[str, float]
    errors: tuple[str, ...]
    runtime: dict[str, int | float | str | None]


@dataclass(frozen=True)
class LegalEvaluationReport:
    version: str
    cases: int
    metrics: dict[str, float]
    results: tuple[EvaluationResult, ...]

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def load_legal_gold_dataset(path: Path) -> LegalGoldDataset:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise LegalEvaluationError(f"cannot load legal Agent dataset: {path.name}") from exc
    if not isinstance(payload, dict):
        raise LegalEvaluationError("legal Agent dataset must be an object")
    return LegalGoldDataset.from_dict(payload)


def _parse_evidence(value: Any) -> tuple[ExpectedEvidence, ...]:
    if not isinstance(value, list) or not value:
        raise LegalEvaluationError("expected_evidence must be a non-empty list")
    if any(not isinstance(item, dict) for item in value):
        raise LegalEvaluationError("expected_evidence entries must be objects")
    return tuple(ExpectedEvidence.from_dict(item) for item in value)


def _parse_strings(value: Any, field: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not value:
        raise LegalEvaluationError(f"{field} must be a non-empty string list")
    if any(not isinstance(item, str) or not item.strip() for item in value):
        raise LegalEvaluationError(f"{field} must contain non-blank strings")
    return tuple(item.strip() for item in value)
