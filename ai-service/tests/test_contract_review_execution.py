import json
import unittest
from unittest.mock import AsyncMock, Mock

from fastapi.testclient import TestClient
from langchain_core.documents import Document

from app.agent.graph import build_agent_graph, create_initial_agent_state
from app.api.chat import get_llm_service
from app.api.rag_chat import get_retriever
from app.main import app
from app.rag.retriever import DocumentRetriever
from app.schemas.legal_report import LegalRiskReport
from app.services.llm_service import LLMService
from app.skill.bootstrap import ensure_contract_review_skill
from app.skill.executor import SkillExecutor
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
                    "evidence": "[资料1] 合同检索证据。",
                    "suggestion": "建议进一步协商修改。",
                }
            ],
            "recommendations": ["由律师结合完整合同复核。"],
            "sources": [],
        },
        ensure_ascii=False,
    )


class ContractReviewExecutorTest(unittest.IsolatedAsyncioTestCase):
    async def test_executor_retrieves_context_and_calls_deepseek(self) -> None:
        retriever = Mock(spec=DocumentRetriever)
        retriever.search.return_value = [
            Document(
                page_content="本合同自动续期一年，乙方须提前九十日书面通知方可终止。",
                metadata={"document_id": "doc-1", "filename": "vendor.txt", "chunk_index": 7},
            )
        ]
        llm_service = AsyncMock(spec=LLMService)
        llm_service.chat.return_value = report_json("存在自动续期及较长通知期风险。")
        definition = ensure_contract_review_skill()

        result = await SkillExecutor(retriever, llm_service).execute(
            definition,
            "请审查这份合同的续约风险",
            {"user_id": "user-a", "top_k": 4, "context": {"party": "乙方"}},
        )

        self.assertEqual(definition.name, "commercial-legal.review")
        self.assertIsNotNone(get_skill_executor(definition.name))
        retriever.search.assert_called_once_with("请审查这份合同的续约风险", "user-a", 4)
        llm_service.chat.assert_awaited_once()
        prompt = llm_service.chat.await_args.args[0]
        self.assertIn("commercial-legal.review", prompt)
        self.assertIn("# /review", prompt)
        self.assertIn("自动续期一年", prompt)
        self.assertIn("filename=vendor.txt", prompt)
        self.assertIn("只返回一个合法 JSON 对象", prompt)
        self.assertIsInstance(result.analysis, LegalRiskReport)
        self.assertEqual(result.analysis.summary, "存在自动续期及较长通知期风险。")
        self.assertEqual(
            result.analysis.sources,
            [{"document_id": "doc-1", "filename": "vendor.txt", "chunk_index": 7}],
        )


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
        self.retriever.search.return_value = [
            Document(
                page_content="违约责任上限为合同总价的百分之十。",
                metadata={"source": "contract.txt", "chunk_index": 2},
            )
        ]
        self.llm_service.chat.return_value = report_json(
            "责任上限条款需要结合损失范围审查。",
            "medium",
        )

        response = self.client.post(
            "/agent/skill/chat",
            headers={"X-Service-Token": "development-only-change-me", "X-User-Id": "user-a"},
            json={"skill": "commercial-legal.review", "question": "请分析这份合同风险"},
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
        self.assertEqual(payload["sources"], [{"source": "contract.txt", "chunk_index": 2}])
        self.retriever.search.assert_called_once_with("请分析这份合同风险", "user-a", 5)

    def test_unknown_skill_returns_not_found(self) -> None:
        response = self.client.post(
            "/agent/skill/chat",
            headers={"X-Service-Token": "development-only-change-me", "X-User-Id": "user-a"},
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
            headers={"X-Service-Token": "development-only-change-me", "X-User-Id": "user-a"},
            json={"skill": skill_name, "question": "执行测试"},
        )
        self.assertEqual(response.status_code, 501)


class ContractReviewAgentRoutingTest(unittest.IsolatedAsyncioTestCase):
    async def test_contract_review_intent_routes_to_skill_executor(self) -> None:
        retriever = Mock(spec=DocumentRetriever)
        retriever.search.return_value = [
            Document(
                page_content="付款期限为收到发票后三十日。",
                metadata={"source": "contract.txt"},
            )
        ]
        llm_service = AsyncMock(spec=LLMService)
        llm_service.chat.return_value = report_json("付款期限条款风险较低。", "low")
        graph = build_agent_graph(retriever, llm_service)

        state = await graph.ainvoke(
            create_initial_agent_state("请审查这份合同并分析风险", "user-a", 5)
        )

        self.assertEqual(state["selected_route"], "contract_review")
        self.assertEqual(state["skill_name"], "commercial-legal.review")
        self.assertEqual(state["selected_tool"], "retriever")
        self.assertEqual(state["stages"], ["deciding", "retrieving", "generating"])
        report = LegalRiskReport.model_validate_json(state["answer"])
        self.assertEqual(report.summary, "付款期限条款风险较低。")
        self.assertEqual(report.risk_level, "low")

    async def test_contract_question_without_review_intent_keeps_rag_route(self) -> None:
        retriever = Mock(spec=DocumentRetriever)
        retriever.search.return_value = []
        llm_service = AsyncMock(spec=LLMService)
        llm_service.chat.return_value = "未检索到足够证据。"
        graph = build_agent_graph(retriever, llm_service)
        state = await graph.ainvoke(create_initial_agent_state("合同是否有效？", "user-a", 5))
        self.assertEqual(state["selected_route"], "rag_search")
        self.assertEqual(state["skill_name"], "")


if __name__ == "__main__":
    unittest.main()

