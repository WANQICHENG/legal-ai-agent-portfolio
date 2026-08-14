import logging

from openai import APIError, AsyncOpenAI

from app.core.config import Settings

logger = logging.getLogger(__name__)


class LLMConfigurationError(RuntimeError):
    """Raised when the LLM client cannot be configured."""


class LLMServiceError(RuntimeError):
    """Raised when the upstream LLM request fails."""


class LLMService:
    def __init__(self, settings: Settings) -> None:
        if not settings.deepseek_api_key:
            raise LLMConfigurationError("DEEPSEEK_API_KEY is not configured")

        self._model = settings.deepseek_model
        self._client = AsyncOpenAI(
            api_key=settings.deepseek_api_key,
            base_url=settings.deepseek_base_url,
            timeout=60.0,
            max_retries=1,
        )

    async def chat(self, message: str) -> str:
        try:
            completion = await self._client.chat.completions.create(
                model=self._model,
                messages=[{"role": "user", "content": message}],
                stream=False,
            )
        except APIError as exc:
            logger.exception(
                "DeepSeek chat request failed (request_id=%s)",
                getattr(exc, "request_id", None),
            )
            raise LLMServiceError("DeepSeek service request failed") from exc

        answer = completion.choices[0].message.content if completion.choices else None
        if not answer or not answer.strip():
            raise LLMServiceError("DeepSeek returned an empty response")
        return answer.strip()
