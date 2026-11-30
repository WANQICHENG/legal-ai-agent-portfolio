from __future__ import annotations

import json
import unittest
from unittest.mock import AsyncMock, Mock

from fastapi.testclient import TestClient

from app.agent_core.errors import AgentCoreExecutionError
from app.agent_core.schemas import (
    RiskEvidenceBinding,
    VerifiedAgentResult,
    VerifiedRiskIssue,
)
from app.api.agent_skill import get_skill_execution_service
from app.core.config import Settings
from app.main import app
from app.rag.retriever import DocumentRetriever
from app.schemas.evidence import ContractEvidence
from app.services.llm_service import LLMService
from app.skill.bootstrap import ensure_contract_review_skill
from app.skill.executors.contract_review_executor import ContractReviewExecutor


def real_evidence() -> ContractEvidence:
    return ContractEvidence(
        document_id="doc-A",
        filename="gold.pdf",
        page=4,
        chunk_index=3,
        quote="双方未约定赔偿责任上限。",
    )


def legacy_report_json() -> str:
    return json.dumps(
        {
            "summary": "Legacy report",
            "risk_level": "high",
            "issues": [
                {
                    "clause": "违约责任",
                    "risk": "责任范围较宽",
                    "severity": "high",
                    "evidence_ids": ["E1"],
                    "suggestion": "限制责任范围",
                }
            ],
            "recommendations": ["限制责任范围"],
        }
    )


def verified_result() -> VerifiedAgentResult:
    return VerifiedAgentResult(
        summary="Agent verified report",
        issues=[
            VerifiedRiskIssue(
                candidate_id="R1",
                clause="违约责任",
                risk="责任范围较宽",
                severity="high",
                evidence_ids=["E1"],
                evidence=[real_evidence()],
                evidence_binding=RiskEvidenceBinding(
                    contract_citations=["E1"],
                ),
                suggestion="限制责任范围",
            )
        ],
    )


class FakeRunner:
    def __init__(
        self,
        *,
        result: VerifiedAgentResult | None = None,
        error: Exception | None = None,
    ) -> None:
        self.result = result
        self.error = error
        self.calls: list[dict[str, object]] = []

    async def run(self, **kwargs: object) -> VerifiedAgentResult:
        self.calls.append(kwargs)
        if self.error is not None:
            raise self.error
        assert self.result is not None
        return self.result


class ContractReviewFeatureGateTest(unittest.IsolatedAsyncioTestCase):
    async def test_false_uses_legacy_and_never_calls_agent_runner(self) -> None:
        retriever = Mock(spec=DocumentRetriever)
        retriever.search_evidence.return_value = [real_evidence()]
        llm = AsyncMock(spec=LLMService)
        llm.chat_json.return_value = legacy_report_json()
        runner = FakeRunner(result=verified_result())
        executor = ContractReviewExecutor(
            retriever,
            llm,
            agent_core_v2_enabled=False,
            agent_core_runner=runner,  # type: ignore[arg-type]
        )

        result = await executor.execute(
            ensure_contract_review_skill(),
            "分析合同风险",
            {"user_id": "1", "document_id": "doc-A", "top_k": 4},
        )

        self.assertEqual(result.analysis.summary, "Legacy report")
        self.assertEqual(runner.calls, [])
        retriever.search_evidence.assert_called_once_with(
            "分析合同风险", "1", 4, "doc-A"
        )
        llm.chat_json.assert_awaited_once()

    async def test_true_uses_agent_runner_and_never_calls_legacy_engine(self) -> None:
        retriever = Mock(spec=DocumentRetriever)
        llm = AsyncMock(spec=LLMService)
        runner = FakeRunner(result=verified_result())
        executor = ContractReviewExecutor(
            retriever,
            llm,
            agent_core_v2_enabled=True,
            agent_core_runner=runner,  # type: ignore[arg-type]
        )

        result = await executor.execute(
            ensure_contract_review_skill(),
            "分析合同风险",
            {"user_id": "1", "document_id": "doc-A", "top_k": 20},
        )

        self.assertEqual(result.analysis.summary, "Agent verified report")
        self.assertEqual(result.analysis.sources[0]["document_id"], "doc-A")
        self.assertEqual(result.analysis.issues[0].evidence[0], real_evidence())
        self.assertEqual(
            runner.calls,
            [
                {
                    "user_id": "1",
                    "document_id": "doc-A",
                    "question": "分析合同风险",
                    "skill": "commercial-legal.review",
                }
            ],
        )
        retriever.search_evidence.assert_not_called()
        llm.chat_json.assert_not_awaited()

    async def test_true_agent_failure_propagates_without_legacy_fallback(self) -> None:
        retriever = Mock(spec=DocumentRetriever)
        llm = AsyncMock(spec=LLMService)
        runner = FakeRunner(error=AgentCoreExecutionError("agent failed"))
        executor = ContractReviewExecutor(
            retriever,
            llm,
            agent_core_v2_enabled=True,
            agent_core_runner=runner,  # type: ignore[arg-type]
        )

        with self.assertRaisesRegex(AgentCoreExecutionError, "agent failed"):
            await executor.execute(
                ensure_contract_review_skill(),
                "分析合同风险",
                {"user_id": "1", "document_id": "doc-A"},
            )

        self.assertEqual(len(runner.calls), 1)
        retriever.search_evidence.assert_not_called()
        llm.chat_json.assert_not_awaited()

    def test_feature_flag_defaults_false_and_parses_true(self) -> None:
        self.assertFalse(Settings(_env_file=None).agent_core_v2_enabled)
        self.assertTrue(
            Settings(_env_file=None, agent_core_v2_enabled="true").agent_core_v2_enabled
        )


class FailingSkillExecutor:
    async def execute(self, *args: object, **kwargs: object) -> object:
        raise AgentCoreExecutionError("internal details")


class AgentCoreErrorBoundaryTest(unittest.TestCase):
    def setUp(self) -> None:
        app.dependency_overrides[get_skill_execution_service] = lambda: FailingSkillExecutor()
        self.client = TestClient(app)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def test_agent_core_error_maps_to_safe_existing_502_boundary(self) -> None:
        response = self.client.post(
            "/agent/skill/chat",
            headers={
                "X-Service-Token": "development-only-change-me",
                "X-User-Id": "1",
            },
            json={
                "skill": "commercial-legal.review",
                "question": "分析合同风险",
                "context": {"document_id": "doc-A"},
            },
        )

        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["detail"], "Agent contract review failed")
        self.assertNotIn("internal details", response.text)


if __name__ == "__main__":
    unittest.main()
