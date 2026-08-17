import json
import unittest
from unittest.mock import AsyncMock, Mock

from fastapi.testclient import TestClient

from app.agent.graph import build_agent_graph, create_initial_agent_state
from app.api.chat import get_llm_service
from app.api.rag_chat import get_retriever
from app.main import app
from app.rag.retriever import DocumentRetriever
from app.schemas.evidence import ContractEvidence
from app.schemas.legal_report import LegalRiskReport
from app.services.llm_service import LLMService
from app.skill.bootstrap import ensure_contract_review_skill
from app.skill.executor import SkillExecutor
from app.skill.executors.contract_review_executor import ContractReviewScopeError
from app.skill.models import SkillDefinition
from app.skill.registry import get_skill_definition, get_skill_executor, register_skill


def report_json(summary: str, risk_level: str = "high") -> str:
    return json.dumps(
        {
            "summary": summary,
            "risk_level": risk_level,
            "issues": [
                {
                    "clause": "相关条款",
                    "risk": "该条款可能增加合同履行风险。",
                    "severity": risk_level,
                    "evidence_ids": ["E1"],
                    "suggestion": "建议进一步协商修改。",
                }
            ],
            "recommendations": ["由律师结合完整合同复核。"],
        },
        ensure_ascii=False,
    )


def contract_evidence(
    quote: str,
    *,
    document_id: str = "doc-1",
    filename: str = "vendor.txt",
    page: int | None = None,
    chunk_index: int = 7,
) -> ContractEvidence:
    return ContractEvidence(
        document_id=document_id,
        filename=filename,
        page=page,
        chunk_index=chunk_index,
        quote=quote,
    )


class ContractReviewExecutorTest(unittest.IsolatedAsyncioTestCase):
    async def test_executor_retrieves_document_scope_and_calls_deepseek_json(self) -> None:
        retriever = Mock(spec=DocumentRetriever)
        retriever.search_evidence.return_value = [
            contract_evidence(
                "本合同自动续期一年，乙方须提前九十日书面通知方可终止。"
            )
        ]
        llm_service = AsyncMock(spec=LLMService)
        llm_service.chat_json.return_value = report_json(
            "存在自动续期及较长通知期风险。"
        )
        definition = ensure_contract_review_skill()

        result = await SkillExecutor(retriever, llm_service).execute(
            definition,
            "请审查这份合同的续约风险",
            {
                "user_id": "user-a",
                "top_k": 4,
                "document_id": "doc-1",
                "extra_context": {"party": "乙方"},
            },
        )

        self.assertEqual(definition.name, "commercial-legal.review")
        self.assertIsNotNone(get_skill_executor(definition.name))
        retriever.search_evidence.assert_called_once_with(
            "请审查这份合同的续约风险", "user-a", 4, "doc-1"
        )
        llm_service.chat_json.assert_awaited_once()
        llm_service.chat.assert_not_awaited()
        prompt = llm_service.chat_json.await_args.args[0]
        self.assertIn("commercial-legal.review", prompt)
        self.assertIn("# /review", prompt)
        self.assertIn("[E1]", prompt)
        self.assertIn("文件：vendor.txt", prompt)
        self.assertIn("页码：无", prompt)
        self.assertIn("自动续期一年", prompt)
        self.assertIn("严格遵循以下 JSON 结构示例", prompt)
        self.assertIsInstance(result.analysis, LegalRiskReport)
        self.assertEqual(result.analysis.summary, "存在自动续期及较长通知期风险。")
        self.assertEqual(
            result.analysis.issues[0].evidence[0].quote,
            retriever.search_evidence.return_value[0].quote,
        )

    async def test_missing_document_scope_fails_before_retrieval(self) -> None:
        retriever = Mock(spec=DocumentRetriever)
        llm_service = AsyncMock(spec=LLMService)

        with self.assertRaisesRegex(
            ContractReviewScopeError,
            "document_id is required for contract review",
        ):
            await SkillExecutor(retriever, llm_service).execute(
                ensure_contract_review_skill(),
                "请审查这份合同",
                {"user_id": "user-a", "top_k": 5},
            )

        retriever.search_evidence.assert_not_called()
        llm_service.chat_json.assert_not_awaited()


class ContractReviewSkillApiTest(unittest.TestCase):
    def setUp(self) -> None:
        self.retriever = Mock(spec=DocumentRetriever)
        self.llm_service = AsyncMock(spec=LLMService)
        app.dependency_overrides[get_retriever] = lambda: self.retriever
        app.dependency_overrides[get_llm_service] = lambda: self.llm_service
        self.client = TestClient(app)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def test_contract_review_skill_chat_returns_structured_result(self) -> None:
        self.retriever.search_evidence.return_value = [
            contract_evidence(
                "违约责任上限为合同总价的百分之十。",
                filename="contract.txt",
                chunk_index=2,
            )
        ]
        self.llm_service.chat_json.return_value = report_json(
            "责任上限条款需要结合损失范围审查。",
            "medium",
        )

        response = self.client.post(
            "/agent/skill/chat",
            headers={
                "X-Service-Token": "development-only-change-me",
                "X-User-Id": "user-a",
            },
            json={
                "skill": "commercial-legal.review",
                "question": "请分析这份合同风险",
                "context": {"document_id": "doc-1"},
            },
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["skill"], "commercial-legal.review")
        self.assertEqual(payload["analysis"]["risk_level"], "medium")
        self.assertEqual(
            payload["analysis"]["summary"],
            "责任上限条款需要结合损失范围审查。",
        )
        self.assertEqual(payload["analysis"]["sources"], payload["sources"])
        self.assertEqual(payload["analysis"]["issues"][0]["evidence"][0]["page"], None)
        self.retriever.search_evidence.assert_called_once_with(
            "请分析这份合同风险", "user-a", 5, "doc-1"
        )
        self.llm_service.chat_json.assert_awaited_once()
        self.llm_service.chat.assert_not_awaited()

    def test_missing_document_id_returns_clear_bad_request(self) -> None:
        response = self.client.post(
            "/agent/skill/chat",
            headers={
                "X-Service-Token": "development-only-change-me",
                "X-User-Id": "user-a",
            },
            json={"skill": "commercial-legal.review", "question": "请审查合同"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.json()["detail"],
            "document_id is required for contract review",
        )
        self.retriever.search_evidence.assert_not_called()
        self.llm_service.chat_json.assert_not_awaited()

    def test_unknown_skill_returns_not_found(self) -> None:
        response = self.client.post(
            "/agent/skill/chat",
            headers={
                "X-Service-Token": "development-only-change-me",
                "X-User-Id": "user-a",
            },
            json={"skill": "contract_review", "question": "执行审查"},
        )
        self.assertEqual(response.status_code, 404)

    def test_registered_but_unbound_skill_returns_not_implemented(self) -> None:
        skill_name = "test.unbound-definition"
        if get_skill_definition(skill_name) is None:
            register_skill(
                SkillDefinition(
                    name=skill_name,
                    description="Test-only unbound definition",
                    content="# Workflow\n\nNot executable.",
                )
            )
        response = self.client.post(
            "/agent/skill/chat",
            headers={
                "X-Service-Token": "development-only-change-me",
                "X-User-Id": "user-a",
            },
            json={"skill": skill_name, "question": "执行测试"},
        )
        self.assertEqual(response.status_code, 501)


class ContractReviewAgentRoutingTest(unittest.IsolatedAsyncioTestCase):
    async def test_unscoped_contract_review_route_fails_before_retrieval(self) -> None:
        retriever = Mock(spec=DocumentRetriever)
        llm_service = AsyncMock(spec=LLMService)
        graph = build_agent_graph(retriever, llm_service)

        with self.assertRaises(ContractReviewScopeError):
            await graph.ainvoke(
                create_initial_agent_state("请审查这份合同并分析风险", "user-a", 5)
            )

        retriever.search_evidence.assert_not_called()
        llm_service.chat_json.assert_not_awaited()

    async def test_contract_question_without_review_intent_keeps_rag_route(self) -> None:
        retriever = Mock(spec=DocumentRetriever)
        retriever.search.return_value = []
        llm_service = AsyncMock(spec=LLMService)
        llm_service.chat.return_value = "未检索到足够证据。"
        graph = build_agent_graph(retriever, llm_service)
        state = await graph.ainvoke(
            create_initial_agent_state("合同是否有效？", "user-a", 5)
        )
        self.assertEqual(state["selected_route"], "rag_search")
        self.assertEqual(state["skill_name"], "")
        llm_service.chat.assert_awaited_once()
        llm_service.chat_json.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
