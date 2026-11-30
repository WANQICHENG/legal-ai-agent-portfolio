from __future__ import annotations

import json
from pathlib import Path
from typing import Any


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
CASE_DIRECTORY = REPOSITORY_ROOT / "evaluation" / "datasets" / "cases"
REGISTRY_PATH = REPOSITORY_ROOT / "evaluation" / "datasets" / "contracts" / "registry.json"
SCHEMA_PATH = REPOSITORY_ROOT / "evaluation" / "schemas" / "gold_case_schema.json"

EXPECTED_CASE_IDS = {
    "payment-risk-001",
    "renewal-risk-001",
    "breach-risk-001",
    "acceptance-risk-001",
    "termination-risk-001",
}
REQUIRED_CASE_FIELDS = {
    "case_id",
    "category",
    "description",
    "contract",
    "question",
    "expected",
    "notes",
}
REQUIRED_CONTRACT_FIELDS = {"filename", "document_id", "vector_document_id"}
REQUIRED_EXPECTED_FIELDS = {
    "risk_keywords",
    "risk_level",
    "expected_pages",
    "expected_evidence_keywords",
    "expected_sections",
}


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_cases() -> list[dict[str, Any]]:
    return [load_json(path) for path in sorted(CASE_DIRECTORY.glob("*.json"))]


def test_all_gold_case_json_files_load() -> None:
    cases = load_cases()

    assert EXPECTED_CASE_IDS.issubset({case["case_id"] for case in cases})


def test_all_cases_have_required_fields_and_unbound_contract_ids() -> None:
    for case in load_cases():
        assert set(case) == REQUIRED_CASE_FIELDS
        assert set(case["contract"]) == REQUIRED_CONTRACT_FIELDS
        assert REQUIRED_EXPECTED_FIELDS.issubset(set(case["expected"]))
        assert isinstance(case["contract"]["filename"], str)
        assert case["contract"]["filename"].strip()
        assert case["contract"]["document_id"] is None or isinstance(
            case["contract"]["document_id"], str
        )
        assert case["contract"]["vector_document_id"] is None or isinstance(
            case["contract"]["vector_document_id"], str
        )


def test_risk_levels_are_allowed_by_schema() -> None:
    schema = load_json(SCHEMA_PATH)
    allowed_levels = set(
        schema["properties"]["expected"]["properties"]["risk_level"]["enum"]
    )

    assert allowed_levels == {"low", "medium", "high"}
    assert all(case["expected"]["risk_level"] in allowed_levels for case in load_cases())


def test_expected_pages_are_positive_integer_lists() -> None:
    for case in load_cases():
        pages = case["expected"]["expected_pages"]
        assert isinstance(pages, list)
        assert all(
            isinstance(page, int) and not isinstance(page, bool) and page > 0
            for page in pages
        )


def test_contract_registry_format_is_valid() -> None:
    registry = load_json(REGISTRY_PATH)

    assert isinstance(registry, list)
    for contract in registry:
        assert {
            "contract_id",
            "filename",
            "document_id",
            "status",
            "description",
        }.issubset(set(contract))
        assert isinstance(contract["contract_id"], str)
        assert isinstance(contract["filename"], str)
        assert contract["document_id"] is None or isinstance(
            contract["document_id"], str
        )
        assert contract["status"] == "active"
        assert isinstance(contract["description"], str)
