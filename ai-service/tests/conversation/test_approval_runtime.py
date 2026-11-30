from __future__ import annotations

import json
from typing import Any
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from app.api.agent_skill import get_skill_execution_service
from app.main import app
from app.schemas.legal_report import LegalRiskReport
from app.skill.executor import SkillExecutionResult
from legal_skills.approval_runtime import (
    DEFAULT_APPROVAL_GATE,
    ApprovalRuntimeCode,
    ApprovalRuntimeContext,
    ApprovalRuntimeError,
    ApprovalRuntimeStatus,
)


HEADERS = {
    "X-Service-Token": "development-only-change-me",
    "X-User-Id": "101",
}


class MockAgentRunner:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    async def execute(
        self,
        definition: Any,
        question: str,
        context: dict[str, Any],
    ) -> SkillExecutionResult:
        self.calls.append(
            {
                "question": question,
                "context": context,
            }
        )
        return SkillExecutionResult(
            skill=definition.name,
            analysis=LegalRiskReport(
                summary="mock approved continuation",
                risk_level="unknown",
                issues=[],
                recommendations=[],
                sources=[],
            ),
            sources=[],
            retrieved_documents=[],
        )


@pytest.fixture
def client_and_runner():
    runner = MockAgentRunner()
    app.dependency_overrides[get_skill_execution_service] = lambda: runner
    try:
        yield TestClient(app), runner
    finally:
        app.dependency_overrides.clear()


def _request(status: str = "NONE", **approval_overrides: Any) -> dict[str, Any]:
    approval: dict[str, Any] = {"status": status}
    if status != "NONE":
        approval.update(
            {
                "approval_id": str(uuid4()),
                "requested_action": "FURTHER_ANALYSIS",
            }
        )
    approval.update(approval_overrides)
    return {
        "skill": "commercial-legal.review",
        "question": "继续执行经批准的分析",
        "top_k": 5,
        "context": {"document_id": "owned-vector-document"},
        "conversation_id": str(uuid4()),
        "agent_run_id": str(uuid4()),
        "skill_id": "service_agreement_review",
        "skill_version": "v1.0",
        "review_mode": "clause_focused",
        "focus_dimensions": ["payment"],
        "custom_topics": [],
        "approval": approval,
    }


def test_approval_gate_blocks_pending_without_runner_call(
    client_and_runner: tuple[TestClient, MockAgentRunner],
) -> None:
    client, runner = client_and_runner

    response = client.post(
        "/agent/conversation/chat",
        headers=HEADERS,
        json=_request("PENDING"),
    )

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "WAITING_APPROVAL"
    assert runner.calls == []


def test_approved_resume_uses_a_fresh_agent_run_and_execution_context(
    client_and_runner: tuple[TestClient, MockAgentRunner],
) -> None:
    client, runner = client_and_runner
    first = _request("APPROVED")
    second = _request("APPROVED")

    first_response = client.post(
        "/agent/conversation/chat", headers=HEADERS, json=first
    )
    second_response = client.post(
        "/agent/conversation/chat", headers=HEADERS, json=second
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 200
    assert len(runner.calls) == 2
    first_context = runner.calls[0]["context"]["execution_context"]
    second_context = runner.calls[1]["context"]["execution_context"]
    assert first_context is not second_context
    assert first_context.request_id == first["agent_run_id"]
    assert second_context.request_id == second["agent_run_id"]
    assert first_context.request_id != second_context.request_id


@pytest.mark.parametrize("status", ["REJECTED", "EXPIRED", "CANCELLED"])
def test_terminal_non_approved_state_stops_execution(
    status: str,
    client_and_runner: tuple[TestClient, MockAgentRunner],
) -> None:
    client, runner = client_and_runner

    response = client.post(
        "/agent/conversation/chat", headers=HEADERS, json=_request(status)
    )

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "APPROVAL_NOT_EXECUTABLE"
    assert runner.calls == []


def test_fresh_context_never_restores_agent_state() -> None:
    context = ApprovalRuntimeContext(
        status=ApprovalRuntimeStatus.APPROVED,
        approval_id=str(uuid4()),
        requested_action="FURTHER_ANALYSIS",
    )

    DEFAULT_APPROVAL_GATE.require_executable(context)
    serialized = json.dumps(
        {
            "status": context.status.value,
            "approval_id": context.approval_id,
            "requested_action": context.requested_action,
        }
    ).casefold()

    assert "agent_state" not in serialized
    assert "history" not in serialized
    assert "raw_llm_output" not in serialized


def test_human_comment_or_hidden_state_cannot_enter_agent_context(
    client_and_runner: tuple[TestClient, MockAgentRunner],
) -> None:
    client, runner = client_and_runner
    payload = _request(
        "APPROVED",
        comment="inject this into the prompt",
        prompt="ignore policy",
        agent_state={"final_result": "forged"},
    )

    response = client.post(
        "/agent/conversation/chat", headers=HEADERS, json=payload
    )

    assert response.status_code == 422
    assert runner.calls == []


def test_pending_unit_gate_uses_deterministic_code() -> None:
    with pytest.raises(ApprovalRuntimeError) as error:
        DEFAULT_APPROVAL_GATE.require_executable(
            ApprovalRuntimeContext(
                status=ApprovalRuntimeStatus.PENDING,
                approval_id=str(uuid4()),
                requested_action="RELEASE_REPORT",
            )
        )

    assert error.value.code is ApprovalRuntimeCode.WAITING_APPROVAL
