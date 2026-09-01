"""Immutable, content-free metadata for one LLM response envelope."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Literal

EmptyResponseSubtype = Literal[
    "NO_CHOICES",
    "NO_MESSAGE",
    "NO_CONTENT_FIELD",
    "CONTENT_NULL",
    "CONTENT_EMPTY_STRING",
    "CONTENT_WHITESPACE_ONLY",
    "NON_TEXT_RESPONSE",
    "UNKNOWN_EMPTY_RESPONSE",
]


@dataclass(frozen=True, slots=True)
class LLMResponseEnvelopeDiagnostic:
    choice_count: int
    first_choice_present: bool
    message_present: bool
    content_field_present: bool
    content_present: bool
    content_length: int | None
    content_type: str | None
    finish_reason: str | None
    usage_present: bool
    input_tokens: int | None
    output_tokens: int | None
    total_tokens: int | None
    response_model: str
    provider: Literal["deepseek"]
    duration_ms: float
    reasoning_content_present: bool
    reasoning_content_length: int | None
    tool_calls_present: bool
    tool_call_count: int | None
    refusal_present: bool
    refusal_length: int | None
    request_id: str | None
    empty_response_subtype: EmptyResponseSubtype | None
    configured_max_output_tokens: int | None = None
    output_budget_utilization: float | None = None
    configured_timeout_ms: int | None = None

    def to_safe_dict(self) -> dict[str, object]:
        """Serialize only the allowlisted scalar metadata above."""

        return asdict(self)
