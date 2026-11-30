"""Simple JSON models for Phase N1 gold cases."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any


class CaseValidationError(ValueError):
    """Raised when a case file does not match the N1 schema."""


def _required_text(payload: dict[str, Any], field: str) -> str:
    value = payload.get(field)
    if not isinstance(value, str) or not value.strip():
        raise CaseValidationError(f"{field} must be a non-blank string")
    return value.strip()


def _string_list(payload: dict[str, Any], field: str) -> tuple[str, ...]:
    value = payload.get(field)
    if not isinstance(value, list) or not value:
        raise CaseValidationError(f"expected.{field} must be a non-empty list")
    if any(not isinstance(item, str) or not item.strip() for item in value):
        raise CaseValidationError(f"expected.{field} must contain non-blank strings")
    return tuple(item.strip() for item in value)


@dataclass(frozen=True)
class ExpectedResult:
    risk_categories: tuple[str, ...]
    expected_pages: tuple[int, ...]
    required_keywords: tuple[str, ...]

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> ExpectedResult:
        risk_categories = _string_list(payload, "risk_categories")
        keywords = _string_list(payload, "required_keywords")
        pages = payload.get("expected_pages")
        if not isinstance(pages, list) or any(
            not isinstance(page, int) or isinstance(page, bool) or page <= 0
            for page in pages
        ):
            raise CaseValidationError("expected.expected_pages must contain positive integers")
        return cls(risk_categories, tuple(pages), keywords)


@dataclass(frozen=True)
class EvaluationCase:
    case_id: str
    contract_file: str
    question: str
    expected: ExpectedResult
    skill: str = "commercial-legal.review"
    document_id: str | None = None
    user_id: str | None = None
    top_k: int = 5

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> EvaluationCase:
        expected = payload.get("expected")
        if not isinstance(expected, dict):
            raise CaseValidationError("expected must be an object")

        skill = payload.get("skill", "commercial-legal.review")
        if not isinstance(skill, str) or not skill.strip():
            raise CaseValidationError("skill must be a non-blank string")

        document_id = payload.get("document_id")
        user_id = payload.get("user_id")
        for field, value in (("document_id", document_id), ("user_id", user_id)):
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise CaseValidationError(f"{field} must be null or a non-blank string")

        top_k = payload.get("top_k", 5)
        if not isinstance(top_k, int) or isinstance(top_k, bool) or not 1 <= top_k <= 20:
            raise CaseValidationError("top_k must be an integer between 1 and 20")

        return cls(
            case_id=_required_text(payload, "case_id"),
            contract_file=_required_text(payload, "contract_file"),
            question=_required_text(payload, "question"),
            expected=ExpectedResult.from_dict(expected),
            skill=skill.strip(),
            document_id=document_id.strip() if document_id else None,
            user_id=user_id.strip() if user_id else None,
            top_k=top_k,
        )


def load_case(path: Path) -> EvaluationCase:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CaseValidationError(f"cannot read case {path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise CaseValidationError(f"case {path} must contain a JSON object")
    return EvaluationCase.from_dict(payload)


def load_cases(case_directory: Path) -> list[EvaluationCase]:
    if not case_directory.is_dir():
        raise CaseValidationError(f"case directory does not exist: {case_directory}")
    paths = sorted(case_directory.glob("*.json"))
    if not paths:
        raise CaseValidationError(f"case directory contains no JSON cases: {case_directory}")
    cases = [load_case(path) for path in paths]
    case_ids = [case.case_id for case in cases]
    if len(case_ids) != len(set(case_ids)):
        raise CaseValidationError("case_id values must be unique")
    return cases
