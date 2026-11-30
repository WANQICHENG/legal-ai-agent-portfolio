"""Content-free diagnostics for JSON decode and Pydantic schema failures."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from typing import Literal

from pydantic import ValidationError

from app.observability.llm_response_envelope import LLMResponseEnvelopeDiagnostic

_SAFE_SCHEMA_FIELDS = frozenset(
    {
        "issues",
        "clause",
        "risk",
        "severity",
        "evidence_ids",
        "legal_evidence_ids",
        "requires_legal_evidence",
        "suggestion",
        "risk_category",
        "recommendation_focus",
    }
)

StructuredOutputSubtype = Literal[
    "NON_JSON_TEXT",
    "MARKDOWN_FENCED_JSON",
    "JSON_WITH_LEADING_TEXT",
    "JSON_WITH_TRAILING_TEXT",
    "TRUNCATED_JSON",
    "MULTIPLE_JSON_VALUES",
    "INVALID_JSON_SYNTAX",
    "UNKNOWN_JSON_INVALID",
    "SCHEMA_MISSING_FIELD",
    "SCHEMA_TYPE_ERROR",
    "SCHEMA_ENUM_ERROR",
    "SCHEMA_EXTRA_FIELD",
    "SCHEMA_OTHER",
]


@dataclass(frozen=True, slots=True)
class StructuredOutputDiagnostic:
    parse_stage: Literal["json_decode", "schema_validation"]
    subtype: StructuredOutputSubtype
    content_present: bool
    content_length: int
    starts_with_brace: bool
    starts_with_bracket: bool
    ends_with_brace: bool
    ends_with_bracket: bool
    markdown_fence_detected: bool
    leading_non_whitespace_char_type: str
    trailing_non_whitespace_detected: bool
    json_error_code: str | None
    json_error_position_bucket: str | None
    top_level_type: str | None
    validation_error_count: int
    validation_field_paths: tuple[str, ...]
    validation_error_types: tuple[str, ...]
    brace_count: int
    bracket_count: int
    quote_count: int
    newline_count: int
    finish_reason: str | None
    output_tokens: int | None

    def to_safe_dict(self) -> dict[str, object]:
        return asdict(self)


def diagnose_structured_output(
    content: str,
    error: ValidationError,
    *,
    response_envelope: LLMResponseEnvelopeDiagnostic | None = None,
) -> StructuredOutputDiagnostic:
    """Inspect transient structure without retaining content or decoded values."""

    stripped = content.strip()
    starts_with_brace = stripped.startswith("{")
    starts_with_bracket = stripped.startswith("[")
    ends_with_brace = stripped.endswith("}")
    ends_with_bracket = stripped.endswith("]")
    markdown_fence = stripped.startswith("```")
    errors = error.errors(
        include_url=False,
        include_input=False,
        include_context=False,
    )
    error_types = tuple(str(item.get("type", "unknown")) for item in errors)
    field_paths = tuple(safe_validation_field_path(item.get("loc", ())) for item in errors)
    json_invalid = any(item == "json_invalid" for item in error_types)
    scan = _scan_structure(content)
    top_level_type: str | None = None
    trailing_detected = False
    position_bucket: str | None = None

    if json_invalid:
        subtype, trailing_detected, position_bucket = _classify_json_invalid(
            content,
            stripped=stripped,
            markdown_fence=markdown_fence,
            scan=scan,
            finish_reason=(
                response_envelope.finish_reason
                if response_envelope is not None
                else None
            ),
        )
        parse_stage: Literal["json_decode", "schema_validation"] = "json_decode"
        json_error_code: str | None = "json_invalid"
    else:
        parse_stage = "schema_validation"
        subtype = _classify_schema(error_types)
        json_error_code = None
        try:
            decoded = json.loads(content)
        except (json.JSONDecodeError, TypeError, ValueError):
            top_level_type = None
        else:
            top_level_type = _safe_type_name(decoded)

    return StructuredOutputDiagnostic(
        parse_stage=parse_stage,
        subtype=subtype,
        content_present=True,
        content_length=len(content),
        starts_with_brace=starts_with_brace,
        starts_with_bracket=starts_with_bracket,
        ends_with_brace=ends_with_brace,
        ends_with_bracket=ends_with_bracket,
        markdown_fence_detected=markdown_fence,
        leading_non_whitespace_char_type=_leading_char_type(stripped),
        trailing_non_whitespace_detected=trailing_detected,
        json_error_code=json_error_code,
        json_error_position_bucket=position_bucket,
        top_level_type=top_level_type,
        validation_error_count=len(errors),
        validation_field_paths=field_paths,
        validation_error_types=error_types,
        brace_count=scan.brace_count,
        bracket_count=scan.bracket_count,
        quote_count=scan.quote_count,
        newline_count=content.count("\n"),
        finish_reason=(
            response_envelope.finish_reason
            if response_envelope is not None
            else None
        ),
        output_tokens=(
            response_envelope.output_tokens
            if response_envelope is not None
            else None
        ),
    )


@dataclass(frozen=True, slots=True)
class _StructureScan:
    brace_count: int
    bracket_count: int
    quote_count: int
    brace_balance: int
    bracket_balance: int
    unterminated_string: bool


def _scan_structure(content: str) -> _StructureScan:
    brace_count = 0
    bracket_count = 0
    quote_count = 0
    brace_balance = 0
    bracket_balance = 0
    in_string = False
    escaped = False
    for character in content:
        if escaped:
            escaped = False
            continue
        if in_string and character == "\\":
            escaped = True
            continue
        if character == '"':
            quote_count += 1
            in_string = not in_string
            continue
        if in_string:
            continue
        if character == "{":
            brace_count += 1
            brace_balance += 1
        elif character == "}":
            brace_count += 1
            brace_balance -= 1
        elif character == "[":
            bracket_count += 1
            bracket_balance += 1
        elif character == "]":
            bracket_count += 1
            bracket_balance -= 1
    return _StructureScan(
        brace_count=brace_count,
        bracket_count=bracket_count,
        quote_count=quote_count,
        brace_balance=brace_balance,
        bracket_balance=bracket_balance,
        unterminated_string=in_string,
    )


def _classify_json_invalid(
    content: str,
    *,
    stripped: str,
    markdown_fence: bool,
    scan: _StructureScan,
    finish_reason: str | None,
) -> tuple[StructuredOutputSubtype, bool, str]:
    if markdown_fence:
        return "MARKDOWN_FENCED_JSON", False, "start"
    decoder = json.JSONDecoder()
    leading_offset = len(content) - len(content.lstrip())
    try:
        _, end = decoder.raw_decode(content, leading_offset)
    except json.JSONDecodeError as primary_error:
        position_bucket = _position_bucket(primary_error.pos, len(content))
    else:
        trailing = content[end:].strip()
        if trailing:
            try:
                _, second_end = decoder.raw_decode(trailing)
            except json.JSONDecodeError:
                return "JSON_WITH_TRAILING_TEXT", True, "late"
            if not trailing[second_end:].strip():
                return "MULTIPLE_JSON_VALUES", True, "late"
            return "JSON_WITH_TRAILING_TEXT", True, "late"
        return "UNKNOWN_JSON_INVALID", False, "unknown"

    if not stripped:
        return "NON_JSON_TEXT", False, position_bucket
    if not stripped.startswith(("{", "[")):
        candidate_positions = [
            position
            for position in (content.find("{"), content.find("["))
            if position >= 0
        ]
        for position in sorted(candidate_positions):
            try:
                _, end = decoder.raw_decode(content, position)
            except json.JSONDecodeError:
                continue
            if content[:position].strip():
                return (
                    "JSON_WITH_LEADING_TEXT",
                    bool(content[end:].strip()),
                    position_bucket,
                )
        return "NON_JSON_TEXT", False, position_bucket

    structurally_open = (
        scan.brace_balance > 0
        or scan.bracket_balance > 0
        or scan.unterminated_string
    )
    at_end = position_bucket in {"late", "end"}
    if structurally_open and (at_end or finish_reason == "length"):
        return "TRUNCATED_JSON", False, position_bucket
    return "INVALID_JSON_SYNTAX", False, position_bucket


def _classify_schema(error_types: tuple[str, ...]) -> StructuredOutputSubtype:
    if "missing" in error_types:
        return "SCHEMA_MISSING_FIELD"
    if any(item in {"literal_error", "enum"} for item in error_types):
        return "SCHEMA_ENUM_ERROR"
    if "extra_forbidden" in error_types:
        return "SCHEMA_EXTRA_FIELD"
    if any(item.endswith("_type") or item == "model_type" for item in error_types):
        return "SCHEMA_TYPE_ERROR"
    return "SCHEMA_OTHER"


def safe_validation_field_path(location: object) -> str:
    """Render only trusted schema fields; never expose model-generated keys."""

    if not isinstance(location, tuple) or not location:
        return "response"
    path = "response"
    for part in location:
        if isinstance(part, int):
            path += f"[{part}]"
        elif isinstance(part, str) and part in _SAFE_SCHEMA_FIELDS:
            path += f".{part}"
        else:
            path += ".<unrecognized_field>"
    return path


def _leading_char_type(stripped: str) -> str:
    if not stripped:
        return "none"
    first = stripped[0]
    if first == "{":
        return "object_start"
    if first == "[":
        return "array_start"
    if first == "`":
        return "backtick"
    if first == '"':
        return "quote"
    if first.isalpha():
        return "letter"
    if first.isdigit() or first == "-":
        return "number"
    return "other"


def _position_bucket(position: int, length: int) -> str:
    if position <= 0:
        return "start"
    if position >= length:
        return "end"
    ratio = position / max(length, 1)
    if ratio <= 0.25:
        return "early"
    if ratio <= 0.75:
        return "middle"
    return "late"


def _safe_type_name(value: object) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, dict):
        return "object"
    if isinstance(value, list):
        return "array"
    if isinstance(value, str):
        return "string"
    if isinstance(value, (int, float)):
        return "number"
    return "other"
