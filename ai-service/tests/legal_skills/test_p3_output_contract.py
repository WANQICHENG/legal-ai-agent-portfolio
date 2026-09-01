from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location("p3_skill_runtime_validation", ROOT / "evaluation/skill_runtime_validation.py")
assert SPEC is not None and SPEC.loader is not None
RUNTIME_VALIDATION = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUNTIME_VALIDATION)


def _issue(**updates: Any) -> dict[str, Any]:
    issue: dict[str, Any] = {
        "candidate_id": "R1", "severity": "medium", "evidence_ids": ["E1"],
        "risk_category": "PAYMENT_RISK", "requires_legal_evidence": False,
        "dimension_markers": ["data_protection", "payment", "sla", "termination"],
        "perspective_markers": {"neutral": []}, "asserts_legal_claim": True,
        "evidence": [{"document_id": "doc-A", "filename": "service.pdf", "page": 1, "chunk_index": 0}],
        "legal_citations": [],
    }
    issue.update(updates)
    return issue


def _result(issue: dict[str, Any]) -> dict[str, Any]:
    case = {"case_id": "service-clause-focused", "skill_id": "service_agreement_review", "review_mode": "clause_focused", "focus_dimensions": ["payment", "termination"], "expected_dimensions_present": ["payment", "termination"], "expected_perspective": "neutral"}
    trace = {"issues": [issue], "status": "success", "skill_id": "service_agreement_review", "skill_version": "v1.0", "professional_policy_version": "1.0", "review_mode": "clause_focused", "review_mode_version": "v1.0", "perspective": "neutral", "effective_review_dimensions": ["payment", "termination"], "verified_issue_count": 1, "run_id": "run-A", "output_fingerprint": "fingerprint", "trace": [], "metrics": {}}
    return RUNTIME_VALIDATION._safe_success_result(case=case, document_id=19, vector_document_id="doc-A", task_id=19, duration_seconds=1.0, analysis={"issues": [{}]}, metadata={"skill_id": "service_agreement_review", "review_mode": "clause_focused"}, trace=trace)


def test_evaluator_uses_structured_primary_category_not_incidental_text() -> None:
    result = _result(_issue())
    assert result["reported_dimensions"] == ["payment"]
    assert result["focused_scope_precision"] == 1.0
    assert result["unsupported_legal_claim_count"] == 0


def test_evaluator_requires_citation_only_for_structured_legal_claim() -> None:
    assert _result(_issue(requires_legal_evidence=True))["unsupported_legal_claim_count"] == 1


def test_legacy_issue_without_category_uses_existing_text_fallback() -> None:
    issue = _issue(dimension_markers=["payment", "termination"], asserts_legal_claim=False)
    del issue["risk_category"]
    del issue["requires_legal_evidence"]
    result = _result(issue)
    assert result["reported_dimensions"] == ["payment", "termination"]
    assert result["focused_scope_precision"] == 1.0
    assert result["unsupported_legal_claim_count"] == 0
