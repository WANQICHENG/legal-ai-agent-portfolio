import logging
from dataclasses import dataclass

from openai import APIError, AsyncOpenAI

from app.core.config import Settings

logger = logging.getLogger(__name__)

JSON_MAX_TOKENS = 4096


@dataclass(frozen=True, slots=True)
class LLMJSONResponse:
    content: str
    model_name: str
    input_tokens: int | None
    output_tokens: int | None
    total_tokens: int | None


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
        """Run the existing unconstrained text-chat path."""
        try:
            completion = await self._client.chat.completions.create(
                model=self._model,
                messages=[{"role": "user", "content": message}],
                stream=False,
            )
        except APIError as exc:
            self._raise_request_error(exc, "chat")

        answer = completion.choices[0].message.content if completion.choices else None
        return self._require_content(answer)

    @property
    def model_name(self) -> str:
        return self._model

    async def chat_json(self, message: str) -> str:
        """Run a JSON-only completion without changing normal chat behavior."""

        return (await self.chat_json_with_metadata(message)).content

    async def chat_json_with_metadata(self, message: str) -> LLMJSONResponse:
        """Return content plus provider usage for internal observability."""

        try:
            completion = await self._client.chat.completions.create(
                model=self._model,
                messages=[{"role": "user", "content": message}],
                response_format={"type": "json_object"},
                max_tokens=JSON_MAX_TOKENS,
                stream=False,
            )
        except APIError as exc:
            self._raise_request_error(exc, "JSON chat")

        choice = completion.choices[0] if completion.choices else None
        answer = choice.message.content if choice is not None else None
        normalized = self._require_content(answer)
        finish_reason = getattr(choice, "finish_reason", None)
        logger.info(
            "DeepSeek JSON response received (finish_reason=%s, response_length=%d)",
            finish_reason,
            len(normalized),
        )
        usage = getattr(completion, "usage", None)
        response_model = getattr(completion, "model", None)
        return LLMJSONResponse(
            content=normalized,
            model_name=(
                response_model
                if isinstance(response_model, str) and response_model.strip()
                else self._model
            ),
            input_tokens=_usage_token(usage, "prompt_tokens"),
            output_tokens=_usage_token(usage, "completion_tokens"),
            total_tokens=_usage_token(usage, "total_tokens"),
        )

    @staticmethod
    def _require_content(answer: str | None) -> str:
        if not answer or not answer.strip():
            raise LLMServiceError("DeepSeek returned an empty response")
        return answer.strip()

    @staticmethod
    def _raise_request_error(exc: APIError, request_kind: str) -> None:
        logger.exception(
            "DeepSeek %s request failed (request_id=%s)",
            request_kind,
            getattr(exc, "request_id", None),
        )
        raise LLMServiceError("DeepSeek service request failed") from exc


def _usage_token(usage: object, field: str) -> int | None:
    value = getattr(usage, field, None)
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return value
    return None
