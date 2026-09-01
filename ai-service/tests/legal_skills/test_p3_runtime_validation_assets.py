from __future__ import annotations

import json
from pathlib import Path

from app.rag.loader import load_document


ROOT = Path(__file__).resolve().parents[3]
MANIFEST = ROOT / "evaluation/datasets/scene_skills/runtime_validation_cases.json"
FIXTURES = ROOT / "evaluation/datasets/scene_skills/runtime_fixtures"
REPORT = ROOT / "evaluation/reports/latest_skill_runtime_validation.json"


def test_runtime_validation_manifest_and_pdf_fixtures_are_deterministic() -> None:
    payload = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert payload["sample_only"] is True
    assert [item["case_id"] for item in payload["cases"]] == [
        "runtime-saas-comprehensive",
        "runtime-saas-party-a",
        "runtime-saas-party-b",
        "runtime-nda-comprehensive",
        "runtime-service-clause-focused",
    ]
    assert payload["cases"][1]["fixture"] == payload["cases"][2]["fixture"]
    assert payload["cases"][4]["focus_dimensions"] == ["payment", "termination"]
    expected_pages = {
        "synthetic_saas_agreement.pdf": 4,
        "synthetic_nda.pdf": 3,
        "synthetic_service_agreement.pdf": 3,
    }
    for filename, page_count in expected_pages.items():
        path = FIXTURES / filename
        documents = load_document(filename, path.read_bytes())
        assert len(documents) == page_count
        assert [item.metadata["page"] for item in documents] == list(
            range(1, page_count + 1)
        )


def test_blocked_runtime_report_is_bounded_and_content_free() -> None:
    payload = json.loads(REPORT.read_text(encoding="utf-8"))
    assert payload["status"] == "blocked"
    assert payload["scenario_count_planned"] == 5
    assert payload["scenario_count_attempted"] == payload["attempt_count"] == 4
    assert payload["attempt_count"] <= 5
    assert payload["scenarios"][-1]["status"] == "not_run_due_block_condition"
    serialized = json.dumps(payload, ensure_ascii=False).lower()
    for forbidden in (
        "password",
        "jwt",
        "api_key",
        "contract_text",
        "raw_llm_output",
        '"prompt"',
        '"user_id"',
        '"quote"',
        '"clause"',
        '"suggestion"',
    ):
        assert forbidden not in serialized
