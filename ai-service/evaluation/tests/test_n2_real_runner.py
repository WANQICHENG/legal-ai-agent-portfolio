from __future__ import annotations

from dataclasses import replace
import json
from pathlib import Path
import sys
from typing import Any, Mapping

import pytest


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from evaluation.n2_models import (
    AUTHORIZED_CONTRACT,
    BoundEvaluationCase,
    load_selected_bound_cases,
)
from evaluation.runner import (
    AgentEvaluationError,
    BackendAgentClient,
    MissingEvaluationAuthenticationToken,
    RealEvaluationRunner,
    UnauthorizedEvaluationContract,
)


CASE_DIRECTORY = REPOSITORY_ROOT / "evaluation" / "datasets" / "cases"


def legal_report(case: BoundEvaluationCase) -> dict[str, Any]:
    case_data = {
        "付款": ("付款期限", 2, "付款期限为九十日"),
        "自动续期": ("自动续期", 3, "合同自动续期"),
        "违约责任": ("违约责任", 4, "违约责任条款"),
    }
    label, page, quote = case_data[case.gold.category]
    return {
        "summary": f"发现{label}风险。",
        "risk_level": case.gold.expected.risk_level,
        "issues": [
            {
                "clause": label,
                "risk": f"{label}安排需要进一步审查。",
                "severity": case.gold.expected.risk_level,
                "evidence": [
                    {
                        "document_id": AUTHORIZED_CONTRACT.vector_document_id,
                        "filename": AUTHORIZED_CONTRACT.filename,
                        "page": page,
                        "chunk_index": 1,
                        "quote": quote,
                    }
                ],
                "suggestion": "建议进一步明确条款。",
            }
        ],
        "recommendations": ["建议进行人工复核。"],
        "sources": [],
    }


class MockAgentClient:
    def __init__(self, *, fail_on_call: int | None = None) -> None:
        self.calls: list[str] = []
        self.fail_on_call = fail_on_call

    def evaluate(self, case: BoundEvaluationCase) -> Mapping[str, Any]:
        self.calls.append(case.gold.case_id)
        if self.fail_on_call == len(self.calls):
            raise AgentEvaluationError("mock Agent failure")
        return {
            "code": 200,
            "message": "success",
            "data": {
                "skill": "commercial-legal.review",
                "analysis": legal_report(case),
                "sources": [],
            },
        }


def test_runner_loads_only_three_cases_bound_to_authorized_contract() -> None:
    cases = load_selected_bound_cases(CASE_DIRECTORY)

    assert [case.gold.case_id for case in cases] == [
        "payment-risk-gold-001",
        "renewal-risk-gold-001",
        "breach-risk-gold-001",
    ]
    assert all(case.contract == AUTHORIZED_CONTRACT for case in cases)
    assert all(case.contract.database_document_id == "18" for case in cases)


def test_mock_agent_response_is_scored_and_reported(tmp_path: Path) -> None:
    output = tmp_path / "latest.json"
    client = MockAgentClient()

    report = RealEvaluationRunner(client).run(CASE_DIRECTORY, output)
    payload = json.loads(output.read_text(encoding="utf-8"))

    assert report.summary == {"total_cases": 3, "passed": 3, "failed": 0}
    assert client.calls == [
        "payment-risk-gold-001",
        "renewal-risk-gold-001",
        "breach-risk-gold-001",
    ]
    assert payload["contract"] == {
        "filename": "citation_v1_gold_contract.pdf",
        "document_id": "18",
    }
    assert all(case["total_score"] == 5 for case in payload["cases"])
    assert all(case["evidence_page_match_score"] == 1 for case in payload["cases"])
    assert all(
        case["evidence_keyword_match_score"] == 1 for case in payload["cases"]
    )


def test_optional_runtime_metrics_extend_report_without_changing_scores(
    tmp_path: Path,
) -> None:
    output = tmp_path / "latest.json"

    report = RealEvaluationRunner(
        MockAgentClient(),
        runtime_metrics_provider=lambda case: {
            "llm_calls": 3,
            "tokens": 5200,
            "duration_ms": 18000.0,
            "estimated_cost": None,
        },
    ).run(CASE_DIRECTORY, output)

    self_case = report.cases[0]
    assert self_case.total_score == 5
    assert self_case.runtime_metrics == {
        "llm_calls": 3,
        "tokens": 5200,
        "duration_ms": 18000.0,
        "estimated_cost": None,
    }


def test_agent_failure_does_not_generate_report(tmp_path: Path) -> None:
    output = tmp_path / "latest.json"

    with pytest.raises(AgentEvaluationError, match="mock Agent failure"):
        RealEvaluationRunner(MockAgentClient(fail_on_call=2)).run(
            CASE_DIRECTORY,
            output,
        )

    assert not output.exists()


def test_missing_jwt_fails_safely() -> None:
    with pytest.raises(
        MissingEvaluationAuthenticationToken,
        match="Missing evaluation authentication token",
    ):
        BackendAgentClient.from_environment(environ={})


def test_unauthorized_document_id_is_rejected_before_transport() -> None:
    calls: list[object] = []

    def forbidden_transport(*args: object, **kwargs: object) -> object:
        calls.append((args, kwargs))
        raise AssertionError("transport must not be called")

    client = BackendAgentClient("test-only-jwt", urlopen=forbidden_transport)
    authorized_case = load_selected_bound_cases(CASE_DIRECTORY)[0]
    unauthorized_binding = replace(
        AUTHORIZED_CONTRACT,
        database_document_id="19",
    )
    unauthorized_case = BoundEvaluationCase(
        authorized_case.gold,
        unauthorized_binding,
    )

    with pytest.raises(UnauthorizedEvaluationContract):
        client.evaluate(unauthorized_case)

    assert calls == []


class FakeHttpResponse:
    def __init__(self, payload: dict[str, Any]) -> None:
        self._body = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    def __enter__(self) -> FakeHttpResponse:
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self) -> bytes:
        return self._body


def test_backend_client_uses_existing_document_agent_proxy() -> None:
    captured: list[Any] = []
    case = load_selected_bound_cases(CASE_DIRECTORY)[0]

    def fake_urlopen(http_request: Any, *, timeout: float) -> FakeHttpResponse:
        captured.append((http_request, timeout))
        return FakeHttpResponse(
            {
                "code": 200,
                "message": "success",
                "data": {
                    "analysis": legal_report(case),
                    "skill": "commercial-legal.review",
                    "sources": [],
                },
            }
        )

    response = BackendAgentClient(
        "test-only-jwt",
        base_url="http://backend.test",
        urlopen=fake_urlopen,
    ).evaluate(case)

    sent_request, timeout = captured[0]
    assert sent_request.full_url == "http://backend.test/api/documents/18/agent"
    assert sent_request.get_header("Authorization") == "Bearer test-only-jwt"
    assert json.loads(sent_request.data.decode("utf-8")) == {
        "question": case.gold.question
    }
    assert timeout == 180.0
    assert response["code"] == 200
