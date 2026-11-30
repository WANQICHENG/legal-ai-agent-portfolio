import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from app.api.chat import get_llm_service
from app.core.config import Settings
from app.main import app
from app.services.llm_service import JSON_MAX_TOKENS, LLMService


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
            headers={
                "X-Service-Token": "development-only-change-me",
                "X-User-Id": "user-a",
            },
            json={"message": "解释合同中的违约责任"},
        )

        self.assertEqual(200, response.status_code)
        self.assertEqual(
            {"answer": "合同违约责任应结合具体条款分析。"},
            response.json(),
        )
        self.llm_service.chat.assert_awaited_once_with("解释合同中的违约责任")
        self.llm_service.chat_json.assert_not_awaited()

    def test_chat_rejects_blank_message(self) -> None:
        response = self.client.post(
            "/chat",
            headers={
                "X-Service-Token": "development-only-change-me",
                "X-User-Id": "user-a",
            },
            json={"message": "   "},
        )

        self.assertEqual(422, response.status_code)


class LLMServiceTest(unittest.IsolatedAsyncioTestCase):
    def create_service(self) -> LLMService:
        return LLMService(
            Settings(
                deepseek_api_key="test-key",
                deepseek_base_url="https://example.test",
                deepseek_model="test-model",
            )
        )

    async def test_chat_uses_plain_deepseek_chat_completion(self) -> None:
        service = self.create_service()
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

    async def test_chat_json_enables_json_object_and_max_tokens(self) -> None:
        service = self.create_service()
        service._client.chat.completions.create = AsyncMock(
            return_value=SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        finish_reason="stop",
                        message=SimpleNamespace(content='  {"status":"ok"}  '),
                    )
                ]
            )
        )

        with self.assertLogs("app.services.llm_service", level="INFO") as logs:
            answer = await service.chat_json("return JSON")

        self.assertEqual('{"status":"ok"}', answer)
        self.assertGreaterEqual(JSON_MAX_TOKENS, 2048)
        service._client.chat.completions.create.assert_awaited_once_with(
            model="test-model",
            messages=[{"role": "user", "content": "return JSON"}],
            response_format={"type": "json_object"},
            max_tokens=JSON_MAX_TOKENS,
            timeout=60.0,
            stream=False,
        )
        self.assertIn("finish_reason=stop", "\n".join(logs.output))
        self.assertIn("response_length=15", "\n".join(logs.output))

    async def test_chat_json_can_disable_thinking_for_compact_output(self) -> None:
        service = self.create_service()
        service._client.chat.completions.create = AsyncMock(
            return_value=SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        finish_reason="stop",
                        message=SimpleNamespace(content='{"status":"ok"}'),
                    )
                ]
            )
        )

        await service.chat_json("return compact JSON", thinking_mode="disabled")

        request = service._client.chat.completions.create.await_args.kwargs
        self.assertEqual(
            request["extra_body"],
            {"thinking": {"type": "disabled"}},
        )


if __name__ == "__main__":
    unittest.main()
