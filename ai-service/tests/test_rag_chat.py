import unittest
from unittest.mock import AsyncMock, Mock

from fastapi.testclient import TestClient
from langchain_core.documents import Document

from app.api.chat import get_llm_service
from app.api.rag_chat import get_retriever
from app.main import app
from app.rag.retriever import DocumentRetriever
from app.services.llm_service import LLMService


class RagChatApiTest(unittest.TestCase):
    def setUp(self) -> None:
        self.retriever = Mock(spec=DocumentRetriever)
        self.llm_service = AsyncMock(spec=LLMService)
        app.dependency_overrides[get_retriever] = lambda: self.retriever
        app.dependency_overrides[get_llm_service] = lambda: self.llm_service
        self.client = TestClient(app)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def test_rag_chat_injects_retrieved_context_into_deepseek_prompt(self) -> None:
        self.retriever.search.return_value = [
            Document(
                page_content="乙方逾期付款的，每日按未付款项的万分之五支付违约金。",
                metadata={"source": "contract.txt", "chunk_index": 3},
            ),
            Document(
                page_content="违约金过分高于损失时，可以依法请求适当调减。",
                metadata={"source": "legal-reference.txt", "page": 2},
            ),
        ]
        self.llm_service.chat.return_value = "合同约定了逾期付款违约金。[资料1]"

        response = self.client.post(
            "/rag/chat",
            headers={"X-Service-Token": "development-only-change-me", "X-User-Id": "user-a"},
            json={"question": "逾期付款有什么责任？", "top_k": 2},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"answer": "合同约定了逾期付款违约金。[资料1]"},
        )
        self.retriever.search.assert_called_once_with("逾期付款有什么责任？", "user-a", 2)
        self.llm_service.chat.assert_awaited_once()

        prompt = self.llm_service.chat.await_args.args[0]
        self.assertIn("逾期付款有什么责任？", prompt)
        self.assertIn("[资料1]", prompt)
        self.assertIn("每日按未付款项的万分之五支付违约金", prompt)
        self.assertIn("source=contract.txt", prompt)
        self.assertIn("chunk_index=3", prompt)
        self.assertIn("[资料2]", prompt)
        self.assertIn("可以依法请求适当调减", prompt)
        self.assertIn("证据不足", prompt)

    def test_rag_chat_rejects_blank_question(self) -> None:
        response = self.client.post(
            "/rag/chat",
            headers={"X-Service-Token": "development-only-change-me", "X-User-Id": "user-a"},
            json={"question": "   "},
        )

        self.assertEqual(response.status_code, 422)
        self.retriever.search.assert_not_called()
        self.llm_service.chat.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()

