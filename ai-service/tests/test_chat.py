import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from app.api.chat import get_llm_service
from app.core.config import Settings
from app.main import app
from app.services.llm_service import LLMService


class ChatApiTest(unittest.TestCase):
    def setUp(self) -> None:
        self.llm_service = AsyncMock(spec=LLMService)
        app.dependency_overrides[get_llm_service] = lambda: self.llm_service
        self.client = TestClient(app)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def test_chat_returns_model_answer(self) -> None:
        self.llm_service.chat.return_value = "合同违约责任应结合具体条款分析。"

        response = self.client.post(
            "/chat",
            headers={"X-Service-Token": "development-only-change-me", "X-User-Id": "user-a"},
            json={"message": "解释合同中的违约责任"},
        )

        self.assertEqual(200, response.status_code)
        self.assertEqual(
            {"answer": "合同违约责任应结合具体条款分析。"},
            response.json(),
        )
        self.llm_service.chat.assert_awaited_once_with("解释合同中的违约责任")

    def test_chat_rejects_blank_message(self) -> None:
        response = self.client.post("/chat",
            headers={"X-Service-Token": "development-only-change-me", "X-User-Id": "user-a"}, json={"message": "   "})

        self.assertEqual(422, response.status_code)


class LLMServiceTest(unittest.IsolatedAsyncioTestCase):
    async def test_chat_uses_deepseek_chat_completion(self) -> None:
        service = LLMService(
            Settings(
                deepseek_api_key="test-key",
                deepseek_base_url="https://example.test",
                deepseek_model="test-model",
            )
        )
        service._client.chat.completions.create = AsyncMock(
            return_value=SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(content="  model answer  ")
                    )
                ]
            )
        )

        answer = await service.chat("question")

        self.assertEqual("model answer", answer)
        service._client.chat.completions.create.assert_awaited_once_with(
            model="test-model",
            messages=[{"role": "user", "content": "question"}],
            stream=False,
        )
