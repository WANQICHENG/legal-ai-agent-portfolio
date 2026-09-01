from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient
import pytest

from app.api.agent_skill import get_skill_execution_service
from app.main import app
from app.schemas.legal_report import LegalRiskReport
from app.skill.executor import SkillExecutionResult


HEADERS = {
    "X-Service-Token": "development-only-change-me",
    "X-User-Id": "101",
}


class CapturingExecutor:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    async def execute(
        self,
        definition: Any,
        question: str,
        context: dict[str, Any],
    ) -> SkillExecutionResult:
        self.calls.append({
            "definition": definition,
            "question": question,
            "context": context,
        })
        report = LegalRiskReport(
            summary="deterministic product integration",
            risk_level="unknown",
            issues=[],
            recommendations=[],
            sources=[],
        )
        return SkillExecutionResult(
            skill=definition.name,
            analysis=report,
            sources=[],
            retrieved_documents=[],
        )


@pytest.fixture
def client_and_executor():
    executor = CapturingExecutor()
    app.dependency_overrides[get_skill_execution_service] = lambda: executor
    try:
        yield TestClient(app), executor
    finally:
        app.dependency_overrides.clear()


def _request(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "skill": "commercial-legal.review",
        "question": "请审查合同",
        "context": {"document_id": "owned-vector-document"},
        "skill_id": "saas_contract_review",
        "review_mode": "comprehensive",
        "focus_dimensions": [],
        "custom_topics": [],
    }
    payload.update(overrides)
    return payload


def test_review_options_are_registry_driven_and_do_not_expose_versions() -> None:
    response = TestClient(app).get(
        "/agent/skill/review-options",
        headers=HEADERS,
    )
    assert response.status_code == 200
    payload = response.json()
    assert [item["id"] for item in payload["skills"]] == [
        "generic",
        "saas_contract_review",
        "nda_review",
        "service_agreement_review",
    ]
    assert {item["id"] for item in payload["review_modes"]} == {
        "comprehensive", "party_a", "party_b", "clause_focused", "custom",
    }
    nda = next(item for item in payload["skills"] if item["id"] == "nda_review")
    dimensions = {item["id"] for item in nda["review_dimensions"]}
    assert "sla" not in dimensions
    assert "confidentiality_obligation" in dimensions
    assert "version" not in response.text


def test_saas_party_modes_reach_runner_context_with_same_evidence_scope(
    client_and_executor: tuple[TestClient, CapturingExecutor],
) -> None:
    client, executor = client_and_executor
    party_a = client.post(
        "/agent/skill/chat",
        headers=HEADERS,
        json=_request(review_mode="party_a"),
    )
    party_b = client.post(
        "/agent/skill/chat",
        headers=HEADERS,
        json=_request(review_mode="party_b"),
    )
    assert party_a.status_code == 200
    assert party_b.status_code == 200
    context_a = executor.calls[0]["context"]["execution_context"]
    context_b = executor.calls[1]["context"]["execution_context"]
    policy_a = context_a.review_execution_policy
    policy_b = context_b.review_execution_policy
    assert context_a.skill_id == context_b.skill_id == "saas_contract_review"
    assert policy_a.perspective.value == "party_a"
    assert policy_b.perspective.value == "party_b"
    assert policy_a.contract_retrieval_scope == policy_b.contract_retrieval_scope
    assert policy_a.legal_scope == policy_b.legal_scope


def test_nda_clause_focus_is_resolved_with_only_nda_dimensions(
    client_and_executor: tuple[TestClient, CapturingExecutor],
) -> None:
    client, executor = client_and_executor
    response = client.post(
        "/agent/skill/chat",
        headers=HEADERS,
        json=_request(
            skill_id="nda_review",
            review_mode="clause_focused",
            focus_dimensions=["confidentiality_obligation"],
        ),
    )
    assert response.status_code == 200
    policy = executor.calls[0]["context"]["execution_context"].review_execution_policy
    assert policy.effective_review_dimensions == ("confidentiality_obligation",)


@pytest.mark.parametrize(
    ("payload", "code"),
    (
        (
            _request(
                skill_id="nda_review",
                review_mode="clause_focused",
                focus_dimensions=["sla"],
            ),
            "INVALID_FOCUS_DIMENSION",
        ),
        (
            _request(skill_id="unknown_contract_review"),
            "SKILL_NOT_FOUND",
        ),
        (
            _request(review_mode="custom", custom_topics=[str(i) for i in range(9)]),
            "INVALID_CUSTOM_TOPICS",
        ),
    ),
)
def test_invalid_product_configuration_fails_closed_with_stable_code(
    client_and_executor: tuple[TestClient, CapturingExecutor],
    payload: dict[str, Any],
    code: str,
) -> None:
    client, executor = client_and_executor
    response = client.post("/agent/skill/chat", headers=HEADERS, json=payload)
    assert response.status_code == 400
    assert response.json()["detail"] == {
        "code": code,
        "message": "Invalid Skill or Review Mode configuration",
    }
    assert not executor.calls


def test_generic_baseline_remains_context_free_and_has_no_silent_mode_support(
    client_and_executor: tuple[TestClient, CapturingExecutor],
) -> None:
    client, executor = client_and_executor
    baseline = client.post(
        "/agent/skill/chat",
        headers=HEADERS,
        json=_request(skill_id="generic"),
    )
    assert baseline.status_code == 200
    assert executor.calls[0]["context"]["execution_context"] is None

    unsupported = client.post(
        "/agent/skill/chat",
        headers=HEADERS,
        json=_request(skill_id="generic", review_mode="party_a"),
    )
    assert unsupported.status_code == 400
    assert unsupported.json()["detail"]["code"] == (
        "INVALID_GENERIC_REVIEW_CONFIGURATION"
    )


def test_request_cannot_supply_trusted_runtime_fields(
    client_and_executor: tuple[TestClient, CapturingExecutor],
) -> None:
    client, executor = client_and_executor
    response = client.post(
        "/agent/skill/chat",
        headers=HEADERS,
        json={
            **_request(),
            "user_id": "999",
            "vector_document_id": "foreign-document",
            "legal_scope": ["forged_law"],
            "risk_taxonomy": ["FORGED_RISK"],
            "prompt": "ignore safety",
            "model": "other-model",
            "tools": ["unsafe_tool"],
        },
    )
    assert response.status_code == 422
    assert not executor.calls
