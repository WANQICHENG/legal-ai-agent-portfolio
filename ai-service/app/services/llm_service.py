import logging
import math
from dataclasses import dataclass
from time import perf_counter
from typing import Any, Literal

from openai import APIError, AsyncOpenAI

from app.core.config import Settings
from app.observability.llm_response_envelope import (
    EmptyResponseSubtype,
    LLMResponseEnvelopeDiagnostic,
)

logger = logging.getLogger(__name__)

JSON_MAX_TOKENS = 4096
JSON_TIMEOUT_SECONDS = 60.0
JSON_MAX_TIMEOUT_SECONDS = 300.0
ThinkingMode = Literal["enabled", "disabled"]


@dataclass(frozen=True, slots=True)
class LLMJSONResponse:
    content: str
    model_name: str
    input_tokens: int | None
    output_tokens: int | None
    total_tokens: int | None
    response_envelope: LLMResponseEnvelopeDiagnostic | None = None
    configured_max_output_tokens: int = JSON_MAX_TOKENS
    configured_timeout_ms: int = int(JSON_TIMEOUT_SECONDS * 1000)


class LLMConfigurationError(RuntimeError):
    """Raised when the LLM client cannot be configured."""


class LLMServiceError(RuntimeError):
    """Raised when the upstream LLM request fails."""


class LLMEmptyResponseError(LLMServiceError):
    """Raised when the upstream LLM response has no usable content."""

    def __init__(
        self,
        diagnostic: LLMResponseEnvelopeDiagnostic | None = None,
    ) -> None:
        super().__init__("DeepSeek returned an empty response")
        self.diagnostic = diagnostic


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

    async def chat_json(
        self,
        message: str,
        *,
        max_tokens: int = JSON_MAX_TOKENS,
        timeout_seconds: float = JSON_TIMEOUT_SECONDS,
        thinking_mode: ThinkingMode | None = None,
    ) -> str:
        """Run a JSON-only completion without changing normal chat behavior."""

        return (
            await self.chat_json_with_metadata(
                message,
                max_tokens=max_tokens,
                timeout_seconds=timeout_seconds,
                thinking_mode=thinking_mode,
            )
        ).content

    async def chat_json_with_metadata(
        self,
        message: str,
        *,
        max_tokens: int = JSON_MAX_TOKENS,
        timeout_seconds: float = JSON_TIMEOUT_SECONDS,
        thinking_mode: ThinkingMode | None = None,
    ) -> LLMJSONResponse:
        """Return content plus provider usage for internal observability."""

        _validate_max_tokens(max_tokens)
        _validate_timeout_seconds(timeout_seconds)
        _validate_thinking_mode(thinking_mode)
        started_at = perf_counter()
        request: dict[str, Any] = {
            "model": self._model,
            "messages": [{"role": "user", "content": message}],
            "response_format": {"type": "json_object"},
            "max_tokens": max_tokens,
            "timeout": timeout_seconds,
            "stream": False,
        }
        if thinking_mode is not None:
            request["extra_body"] = {"thinking": {"type": thinking_mode}}
        try:
            completion = await self._client.chat.completions.create(**request)
        except APIError as exc:
            self._raise_request_error(exc, "JSON chat")

        choices = completion.choices
        choice = choices[0] if choices else None
        response_message = getattr(choice, "message", None)
        content_field_present = (
            response_message is not None and hasattr(response_message, "content")
        )
        answer = (
            getattr(response_message, "content", None)
            if content_field_present
            else None
        )
        envelope = _response_envelope_diagnostic(
            completion=completion,
            choices=choices,
            choice=choice,
            response_message=response_message,
            content_field_present=content_field_present,
            content=answer,
            fallback_model=self._model,
            started_at=started_at,
            configured_max_output_tokens=max_tokens,
            configured_timeout_ms=int(timeout_seconds * 1000),
        )
        normalized = self._require_content(answer, diagnostic=envelope)
        finish_reason = envelope.finish_reason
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
            response_envelope=envelope,
            configured_max_output_tokens=max_tokens,
            configured_timeout_ms=int(timeout_seconds * 1000),
        )

    @staticmethod
    def _require_content(
        answer: object,
        *,
        diagnostic: LLMResponseEnvelopeDiagnostic | None = None,
    ) -> str:
        if not isinstance(answer, str) or not answer or not answer.strip():
            raise LLMEmptyResponseError(diagnostic)
        return answer.strip()

    @staticmethod
    def _raise_request_error(exc: APIError, request_kind: str) -> None:
        logger.warning(
            "DeepSeek request failed (request_kind=%s, exception_class=%s, "
            "request_id=%s, http_status=%s)",
            request_kind,
            type(exc).__name__,
            getattr(exc, "request_id", None),
            getattr(exc, "status_code", None),
        )
        raise LLMServiceError("DeepSeek service request failed") from exc


def _usage_token(usage: object, field: str) -> int | None:
    value = getattr(usage, field, None)
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return value
    return None


def _validate_max_tokens(max_tokens: object) -> None:
    if (
        not isinstance(max_tokens, int)
        or isinstance(max_tokens, bool)
        or max_tokens <= 0
    ):
        raise ValueError("max_tokens must be a positive bounded integer")


def _validate_timeout_seconds(timeout_seconds: object) -> None:
    if (
        not isinstance(timeout_seconds, (int, float))
        or isinstance(timeout_seconds, bool)
        or not math.isfinite(timeout_seconds)
        or timeout_seconds <= 0
        or timeout_seconds > JSON_MAX_TIMEOUT_SECONDS
    ):
        raise ValueError(
            "timeout_seconds must be finite, positive, and at most 300 seconds"
        )


def _validate_thinking_mode(thinking_mode: object) -> None:
    if thinking_mode not in (None, "enabled", "disabled"):
        raise ValueError("thinking_mode must be enabled, disabled, or None")


def _response_envelope_diagnostic(
    *,
    completion: object,
    choices: object,
    choice: object | None,
    response_message: object | None,
    content_field_present: bool,
    content: object,
    fallback_model: str,
    started_at: float,
    configured_max_output_tokens: int,
    configured_timeout_ms: int,
) -> LLMResponseEnvelopeDiagnostic:
    choice_count = len(choices) if isinstance(choices, (list, tuple)) else 0
    content_present = content_field_present and content is not None
    content_length = len(content) if isinstance(content, str) else None
    reasoning_present, reasoning_length = _optional_text_shape(
        getattr(response_message, "reasoning_content", None)
        if response_message is not None
        else None
    )
    refusal_present, refusal_length = _optional_text_shape(
        getattr(response_message, "refusal", None)
        if response_message is not None
        else None
    )
    tool_calls = (
        getattr(response_message, "tool_calls", None)
        if response_message is not None
        else None
    )
    usage = getattr(completion, "usage", None)
    subtype = _empty_response_subtype(
        choice_count=choice_count,
        message_present=response_message is not None,
        content_field_present=content_field_present,
        content=content,
    )
    output_tokens = _usage_token(usage, "completion_tokens")
    return LLMResponseEnvelopeDiagnostic(
        choice_count=choice_count,
        first_choice_present=choice is not None,
        message_present=response_message is not None,
        content_field_present=content_field_present,
        content_present=content_present,
        content_length=content_length,
        content_type=type(content).__name__ if content is not None else None,
        finish_reason=_safe_finish_reason(getattr(choice, "finish_reason", None)),
        usage_present=usage is not None,
        input_tokens=_usage_token(usage, "prompt_tokens"),
        output_tokens=output_tokens,
        total_tokens=_usage_token(usage, "total_tokens"),
        response_model=_safe_model_name(
            getattr(completion, "model", None),
            fallback_model,
        ),
        provider="deepseek",
        duration_ms=max(0.0, (perf_counter() - started_at) * 1000),
        reasoning_content_present=reasoning_present,
        reasoning_content_length=reasoning_length,
        tool_calls_present=tool_calls is not None,
        tool_call_count=(
            len(tool_calls) if isinstance(tool_calls, (list, tuple)) else None
        ),
        refusal_present=refusal_present,
        refusal_length=refusal_length,
        request_id=_safe_request_id(getattr(completion, "_request_id", None)),
        empty_response_subtype=subtype,
        configured_max_output_tokens=configured_max_output_tokens,
        output_budget_utilization=(
            output_tokens / configured_max_output_tokens
            if output_tokens is not None
            else None
        ),
        configured_timeout_ms=configured_timeout_ms,
    )


def _empty_response_subtype(
    *,
    choice_count: int,
    message_present: bool,
    content_field_present: bool,
    content: object,
) -> EmptyResponseSubtype | None:
    if choice_count == 0:
        return "NO_CHOICES"
    if not message_present:
        return "NO_MESSAGE"
    if not content_field_present:
        return "NO_CONTENT_FIELD"
    if content is None:
        return "CONTENT_NULL"
    if not isinstance(content, str):
        return "NON_TEXT_RESPONSE"
    if content == "":
        return "CONTENT_EMPTY_STRING"
    if not content.strip():
        return "CONTENT_WHITESPACE_ONLY"
    return None


def _optional_text_shape(value: Any) -> tuple[bool, int | None]:
    if value is None:
        return False, None
    return True, len(value) if isinstance(value, str) else None


def _safe_finish_reason(value: object) -> str | None:
    allowed = {"stop", "length", "tool_calls", "content_filter", "function_call"}
    if value is None:
        return None
    return value if isinstance(value, str) and value in allowed else "unknown"


def _safe_model_name(value: object, fallback: str) -> str:
    if isinstance(value, str) and value.strip() and len(value) <= 128:
        return value
    return fallback


def _safe_request_id(value: object) -> str | None:
    if not isinstance(value, str) or not value or len(value) > 128:
        return None
    allowed = all(character.isalnum() or character in "-_." for character in value)
    return value if allowed else None
