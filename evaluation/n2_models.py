"""Phase N2 dataset models and the single authorized runtime binding."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any, Iterable


class N2CaseValidationError(ValueError):
    """Raised when an N2 Gold Case is invalid or outside the authorized scope."""


ALLOWED_RISK_LEVELS = frozenset({"low", "medium", "high"})
SELECTED_CASE_IDS = (
    "payment-risk-gold-001",
    "renewal-risk-gold-001",
    "breach-risk-gold-001",
)


def _text(payload: dict[str, Any], field: str) -> str:
    value = payload.get(field)
    if not isinstance(value, str) or not value.strip():
        raise N2CaseValidationError(f"{field} must be a non-blank string")
    return value.strip()


def _strings(payload: dict[str, Any], field: str) -> tuple[str, ...]:
    value = payload.get(field)
    if not isinstance(value, list) or not value:
        raise N2CaseValidationError(f"expected.{field} must be a non-empty list")
    if any(not isinstance(item, str) or not item.strip() for item in value):
        raise N2CaseValidationError(f"expected.{field} contains an invalid value")
    return tuple(item.strip() for item in value)


def _optional_strings(
    payload: dict[str, Any],
    field: str,
    fallback: tuple[str, ...],
) -> tuple[str, ...]:
    value = payload.get(field)
    if value is None:
        return fallback
    if not isinstance(value, list) or any(
        not isinstance(item, str) or not item.strip() for item in value
    ):
        raise N2CaseValidationError(f"expected.{field} contains an invalid value")
    return tuple(item.strip() for item in value)


@dataclass(frozen=True)
class DatasetContract:
    filename: str
    document_id: str | None
    vector_document_id: str | None

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> DatasetContract:
        filename = _text(payload, "filename")
        document_id = payload.get("document_id")
        vector_document_id = payload.get("vector_document_id")
        for field, value in (
            ("document_id", document_id),
            ("vector_document_id", vector_document_id),
        ):
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise N2CaseValidationError(f"contract.{field} must be null or non-blank")
        return cls(
            filename,
            document_id.strip() if document_id else None,
            vector_document_id.strip() if vector_document_id else None,
        )


@dataclass(frozen=True)
class DatasetExpected:
    risk_keywords: tuple[str, ...]
    risk_level: str
    expected_pages: tuple[int, ...]
    evidence_keywords: tuple[str, ...]
    expected_sections: tuple[str, ...]
    expected_keywords: tuple[str, ...]
    expected_risk_categories: tuple[str, ...]

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> DatasetExpected:
        risk_level = _text(payload, "risk_level")
        if risk_level not in ALLOWED_RISK_LEVELS:
            raise N2CaseValidationError("expected.risk_level is invalid")
        pages = payload.get("expected_pages")
        if not isinstance(pages, list) or any(
            not isinstance(page, int) or isinstance(page, bool) or page <= 0
            for page in pages
        ):
            raise N2CaseValidationError("expected.expected_pages is invalid")
        risk_keywords = _strings(payload, "risk_keywords")
        evidence_keywords = _strings(payload, "expected_evidence_keywords")
        return cls(
            risk_keywords=risk_keywords,
            risk_level=risk_level,
            expected_pages=tuple(pages),
            evidence_keywords=evidence_keywords,
            expected_sections=_strings(payload, "expected_sections"),
            expected_keywords=_optional_strings(
                payload,
                "expected_keywords",
                evidence_keywords,
            ),
            expected_risk_categories=_optional_strings(
                payload,
                "expected_risk_categories",
                risk_keywords,
            ),
        )


@dataclass(frozen=True)
class N2GoldCase:
    case_id: str
    category: str
    description: str
    contract: DatasetContract
    question: str
    expected: DatasetExpected
    notes: str

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> N2GoldCase:
        contract = payload.get("contract")
        expected = payload.get("expected")
        if not isinstance(contract, dict) or not isinstance(expected, dict):
            raise N2CaseValidationError("contract and expected must be objects")
        notes = payload.get("notes")
        if not isinstance(notes, str):
            raise N2CaseValidationError("notes must be a string")
        return cls(
            case_id=_text(payload, "case_id"),
            category=_text(payload, "category"),
            description=_text(payload, "description"),
            contract=DatasetContract.from_dict(contract),
            question=_text(payload, "question"),
            expected=DatasetExpected.from_dict(expected),
            notes=notes,
        )


@dataclass(frozen=True)
class AuthorizedContractBinding:
    contract_id: str
    filename: str
    database_document_id: str
    vector_document_id: str
    user_id: str


AUTHORIZED_CONTRACT = AuthorizedContractBinding(
    contract_id="citation-v1-gold-contract",
    filename="citation_v1_gold_contract.pdf",
    database_document_id="18",
    vector_document_id="a48e95df-8db3-458c-a2eb-87b6458f0801",
    user_id="1",
)


@dataclass(frozen=True)
class BoundEvaluationCase:
    gold: N2GoldCase
    contract: AuthorizedContractBinding


def load_n2_case(path: Path) -> N2GoldCase:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise N2CaseValidationError(f"cannot load case {path.name}") from exc
    if not isinstance(payload, dict):
        raise N2CaseValidationError(f"case {path.name} must be an object")
    return N2GoldCase.from_dict(payload)


def bind_case(
    case: N2GoldCase,
    binding: AuthorizedContractBinding = AUTHORIZED_CONTRACT,
) -> BoundEvaluationCase:
    if binding != AUTHORIZED_CONTRACT:
        raise N2CaseValidationError("Unauthorized evaluation contract binding")
    if case.contract.document_id not in (None, binding.database_document_id):
        raise N2CaseValidationError("Case contains an unauthorized document_id")
    if case.contract.vector_document_id not in (None, binding.vector_document_id):
        raise N2CaseValidationError("Case contains an unauthorized vector_document_id")
    return BoundEvaluationCase(case, binding)


def load_selected_bound_cases(
    case_directory: Path,
    selected_ids: Iterable[str] = SELECTED_CASE_IDS,
) -> list[BoundEvaluationCase]:
    selected = tuple(selected_ids)
    cases_by_id = {
        case.case_id: case
        for case in (load_n2_case(path) for path in sorted(case_directory.glob("*.json")))
    }
    missing = [case_id for case_id in selected if case_id not in cases_by_id]
    if missing:
        raise N2CaseValidationError(f"missing selected cases: {', '.join(missing)}")
    return [bind_case(cases_by_id[case_id]) for case_id in selected]
