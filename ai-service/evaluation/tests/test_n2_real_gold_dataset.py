from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from evaluation.n2_models import load_n2_case, load_selected_bound_cases
from evaluation.scoring import (
    score_evidence_keyword_match,
    score_evidence_page_match,
)


CASE_DIRECTORY = REPOSITORY_ROOT / "evaluation" / "datasets" / "cases"
REGISTRY_PATH = (
    REPOSITORY_ROOT / "evaluation" / "datasets" / "contracts" / "registry.json"
)
GOLD_CASES = {
    "payment-risk-gold-001": 2,
    "renewal-risk-gold-001": 3,
    "breach-risk-gold-001": 4,
}
VECTOR_DOCUMENT_ID = "a48e95df-8db3-458c-a2eb-87b6458f0801"


def _report(*, page: int, risk: str, quote: str) -> dict[str, Any]:
    return {
        "risk_level": "medium",
        "issues": [
            {
                "risk": risk,
                "evidence": [
                    {
                        "document_id": VECTOR_DOCUMENT_ID,
                        "filename": "citation_v1_gold_contract.pdf",
                        "page": page,
                        "chunk_index": 1,
                        "quote": quote,
                    }
                ],
            }
        ],
    }


def test_real_gold_cases_load_with_exact_contract_binding() -> None:
    loaded = {
        path.stem: load_n2_case(path)
        for path in CASE_DIRECTORY.glob("*-risk-gold-001.json")
    }

    assert set(loaded) == set(GOLD_CASES)
    for case in loaded.values():
        assert case.contract.filename == "citation_v1_gold_contract.pdf"
        assert case.contract.document_id == "18"
        assert case.contract.vector_document_id == VECTOR_DOCUMENT_ID


def test_registry_contains_validated_gold_contract() -> None:
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    gold = next(
        item for item in registry if item["contract_id"] == "citation-v1-gold-contract"
    )

    assert gold["document_id"] == "18"
    assert gold["vector_document_id"] == VECTOR_DOCUMENT_ID
    assert gold["user_id"] == "1"
    assert gold["validation_status"] == "validated"


def test_real_gold_expected_pages_are_exact() -> None:
    for case_id, expected_page in GOLD_CASES.items():
        case = load_n2_case(CASE_DIRECTORY / f"{case_id}.json")
        assert case.expected.expected_pages == (expected_page,)


def test_real_runner_selects_only_real_gold_cases() -> None:
    selected = load_selected_bound_cases(CASE_DIRECTORY)

    assert [case.gold.case_id for case in selected] == list(GOLD_CASES)
    assert all(case.contract.database_document_id == "18" for case in selected)
    assert all(case.contract.vector_document_id == VECTOR_DOCUMENT_ID for case in selected)


def test_evidence_page_match_is_deterministic() -> None:
    report = _report(page=2, risk="付款期限过长", quote="付款期限为九十日")

    assert score_evidence_page_match([2], report) == 1
    assert score_evidence_page_match([3], report) == 0
    assert score_evidence_page_match([], report) == 0


def test_evidence_keyword_match_uses_risk_or_quote() -> None:
    report = _report(
        page=2,
        risk="付款安排可能造成履约压力",
        quote="甲方应当在发票后九十日内支付全部款项",
    )

    assert score_evidence_keyword_match(["付款", "九十日"], report) == 1
    assert score_evidence_keyword_match(["自动续期"], report) == 0
    assert score_evidence_keyword_match([], report) == 0


def test_real_gold_optional_schema_fields_are_loaded() -> None:
    case = load_n2_case(CASE_DIRECTORY / "payment-risk-gold-001.json")

    assert case.expected.expected_keywords == ("付款", "九十日")
    assert case.expected.expected_risk_categories == ("付款",)
