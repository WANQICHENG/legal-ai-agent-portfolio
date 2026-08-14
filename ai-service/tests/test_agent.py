import unittest
from unittest.mock import AsyncMock, Mock

from fastapi.testclient import TestClient
from langchain_core.documents import Document

from app.api.chat import get_llm_service
from app.api.rag_chat import get_retriever
from app.main import app
from app.rag.retriever import DocumentRetriever
from app.services.llm_service import LLMService


class AgentChatApiTest(unittest.TestCase):
    def setUp(self) -> None:
        self.retriever = Mock(spec=DocumentRetriever)
        self.llm_service = AsyncMock(spec=LLMService)
        app.dependency_overrides[get_retriever] = lambda: self.retriever
        app.dependency_overrides[get_llm_service] = lambda: self.llm_service
        self.client = TestClient(app)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def test_agent_routes_through_rag_tool_and_generates_answer(self) -> None:
        self.retriever.search.return_value = [
            Document(
                page_content="乙方逾期付款时，应按合同约定支付违约金。",
                metadata={"source": "contract.txt", "chunk_index": 2},
            )
        ]
        self.llm_service.chat.return_value = "乙方需要承担逾期付款违约责任。[资料1]"

        response = self.client.post(
            "/agent/chat",
            headers={"X-Service-Token": "development-only-change-me", "X-User-Id": "user-a"},
            json={"question": "逾期付款需要承担什么责任？", "top_k": 3},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"answer": "乙方需要承担逾期付款违约责任。[资料1]"},
        )
        self.retriever.search.assert_called_once_with(
            query="逾期付款需要承担什么责任？",
            user_id="user-a",
            limit=3,
        )
        self.llm_service.chat.assert_awaited_once()
        prompt = self.llm_service.chat.await_args.args[0]
        self.assertIn("逾期付款需要承担什么责任？", prompt)
        self.assertIn("乙方逾期付款时，应按合同约定支付违约金", prompt)
        self.assertIn("source=contract.txt", prompt)
        self.assertIn("[资料1]", prompt)

    def test_agent_handles_empty_retrieval_context(self) -> None:
        self.retriever.search.return_value = []
        self.llm_service.chat.return_value = "未检索到足够证据，无法确认。"

        response = self.client.post(
            "/agent/chat",
            headers={"X-Service-Token": "development-only-change-me", "X-User-Id": "user-a"},
            json={"question": "合同是否有效？"},
        )

        self.assertEqual(response.status_code, 200)
        self.retriever.search.assert_called_once_with(
            query="合同是否有效？",
            user_id="user-a",
            limit=5,
        )
        prompt = self.llm_service.chat.await_args.args[0]
        self.assertIn("未检索到可用资料", prompt)

    def test_agent_rejects_blank_question(self) -> None:
        response = self.client.post(
            "/agent/chat",
            headers={"X-Service-Token": "development-only-change-me", "X-User-Id": "user-a"},
            json={"question": "   "},
        )

        self.assertEqual(response.status_code, 422)
        self.retriever.search.assert_not_called()
        self.llm_service.chat.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()

