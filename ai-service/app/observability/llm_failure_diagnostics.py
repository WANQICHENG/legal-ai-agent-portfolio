"""Safe, cause-aware diagnostics for failures around structured LLM calls."""

from __future__ import annotations

import json
import logging
from collections import deque
from dataclasses import dataclass
from datetime import UTC, datetime
from threading import RLock
from typing import Literal

import httpx
from openai import APIConnectionError, APIStatusError, APITimeoutError
from pydantic import ValidationError

from app.observability.llm_response_envelope import (
    LLMResponseEnvelopeDiagnostic,
)
from app.observability.structured_output_diagnostics import (
    StructuredOutputDiagnostic,
    safe_validation_field_path,
)

logger = logging.getLogger(__name__)

SafeLLMFailureCategory = Literal[
    "llm_transport",
    "llm_timeout",
    "llm_upstream",
    "llm_structured_output",
    "llm_schema_validation",
    "llm_empty_response",
    "llm_policy",
    "internal",
    "unknown",
]


@dataclass(frozen=True, slots=True)
class SafeLLMFailureDetails:
    exception_class: str
    root_cause_class: str
    safe_category: SafeLLMFailureCategory
    validation_error_count: int
    field_paths: tuple[str, ...]
    error_codes: tuple[str, ...]
    http_status: int | None
    response_envelope: LLMResponseEnvelopeDiagnostic | None
    structured_output: StructuredOutputDiagnostic | None


@dataclass(frozen=True, slots=True)
class LegalReasonerFailureDiagnosticEvent:
    event_type: Literal["legal_reasoner_failure"]
    component: Literal["legal_reasoner"]
    node: Literal["legal_reasoner"]
    run_id: str
    stage: str
    exception_class: str
    root_cause_class: str
    safe_category: SafeLLMFailureCategory
    duration_ms: float
    validation_error_count: int
    field_paths: tuple[str, ...]
    error_codes: tuple[str, ...]
    http_status: int | None
    retry_attempt: int | None
    response_envelope: LLMResponseEnvelopeDiagnostic | None
    structured_output: StructuredOutputDiagnostic | None
    timestamp: str


class LegalReasonerFailureDiagnosticCollector:
    """Keep bounded LegalReasoner failure metadata without payload content."""

    def __init__(self, max_events: int = 100) -> None:
        if max_events <= 0:
            raise ValueError("max_events must be positive")
        self._events: deque[LegalReasonerFailureDiagnosticEvent] = deque(
            maxlen=max_events
        )
        self._lock = RLock()

    def record_failure(
        self,
        exc: BaseException,
        *,
        run_id: str,
        stage: str,
        duration_ms: float,
        structured_output: StructuredOutputDiagnostic | None = None,
    ) -> None:
        try:
            details = diagnose_llm_failure(exc, stage=stage)
            event = LegalReasonerFailureDiagnosticEvent(
                event_type="legal_reasoner_failure",
                component="legal_reasoner",
                node="legal_reasoner",
                run_id=run_id,
                stage=stage,
                exception_class=details.exception_class,
                root_cause_class=details.root_cause_class,
                safe_category=details.safe_category,
                duration_ms=max(0.0, duration_ms),
                validation_error_count=details.validation_error_count,
                field_paths=details.field_paths,
                error_codes=details.error_codes,
                http_status=details.http_status,
                retry_attempt=None,
                response_envelope=details.response_envelope,
                structured_output=(
                    structured_output or details.structured_output
                ),
                timestamp=datetime.now(UTC).isoformat(),
            )
            with self._lock:
                self._events.append(event)
            logger.warning(
                "legal_reasoner_failure component=%s node=%s run_id=%s "
                "stage=%s exception_class=%s root_cause_class=%s "
                "safe_category=%s duration_ms=%.2f validation_error_count=%d "
                "field_paths=%s error_codes=%s http_status=%s retry_attempt=%s "
                "response_envelope=%s structured_output=%s",
                event.component,
                event.node,
                event.run_id,
                event.stage,
                event.exception_class,
                event.root_cause_class,
                event.safe_category,
                event.duration_ms,
                event.validation_error_count,
                event.field_paths,
                event.error_codes,
                event.http_status,
                event.retry_attempt,
                (
                    event.response_envelope.to_safe_dict()
                    if event.response_envelope is not None
                    else None
                ),
                (
                    event.structured_output.to_safe_dict()
                    if event.structured_output is not None
                    else None
                ),
            )
        except Exception:
            logger.error("legal_reasoner_failure_diagnostic_recording_failed")

    def events(self) -> tuple[LegalReasonerFailureDiagnosticEvent, ...]:
        with self._lock:
            return tuple(self._events)


def diagnose_llm_failure(
    exc: BaseException,
    *,
    stage: str | None = None,
) -> SafeLLMFailureDetails:
    """Classify an exception chain without inspecting exception messages."""

    chain = _exception_chain(exc)
    validation = next(
        (item for item in chain if isinstance(item, ValidationError)),
        None,
    )
    validation_error_count, field_paths, error_codes = _validation_metadata(
        validation
    )
    http_status = next(
        (
            item.status_code
            for item in chain
            if isinstance(item, APIStatusError)
        ),
        None,
    )
    category = _classify_chain(
        chain,
        error_codes=error_codes,
        stage=stage,
    )
    response_envelope = next(
        (
            diagnostic
            for item in chain
            if isinstance(
                diagnostic := getattr(item, "diagnostic", None),
                LLMResponseEnvelopeDiagnostic,
            )
        ),
        None,
    )
    structured_output = next(
        (
            diagnostic
            for item in chain
            if isinstance(
                diagnostic := getattr(
                    item,
                    "structured_output_diagnostic",
                    None,
                ),
                StructuredOutputDiagnostic,
            )
        ),
        None,
    )
    return SafeLLMFailureDetails(
        exception_class=type(exc).__name__,
        root_cause_class=type(chain[-1]).__name__,
        safe_category=category,
        validation_error_count=validation_error_count,
        field_paths=field_paths,
        error_codes=error_codes,
        http_status=http_status,
        response_envelope=response_envelope,
        structured_output=structured_output,
    )


def _exception_chain(exc: BaseException, *, max_depth: int = 12) -> tuple[BaseException, ...]:
    chain: list[BaseException] = []
    seen: set[int] = set()
    current: BaseException | None = exc
    while current is not None and len(chain) < max_depth and id(current) not in seen:
        chain.append(current)
        seen.add(id(current))
        current = current.__cause__ or (
            current.__context__ if not current.__suppress_context__ else None
        )
    return tuple(chain)


def _classify_chain(
    chain: tuple[BaseException, ...],
    *,
    error_codes: tuple[str, ...],
    stage: str | None,
) -> SafeLLMFailureCategory:
    if any(
        isinstance(item, (APITimeoutError, httpx.TimeoutException, TimeoutError))
        for item in chain
    ):
        return "llm_timeout"
    if any(
        isinstance(item, (APIConnectionError, httpx.TransportError))
        for item in chain
    ):
        return "llm_transport"
    if any(isinstance(item, APIStatusError) for item in chain):
        return "llm_upstream"
    if any(type(item).__name__ == "LLMEmptyResponseError" for item in chain):
        return "llm_empty_response"
    if any(type(item).__name__ == "ProfessionalCandidatePolicyError" for item in chain):
        return "llm_policy"
    if any(isinstance(item, json.JSONDecodeError) for item in chain):
        return "llm_structured_output"
    if any(isinstance(item, ValidationError) for item in chain):
        if any(code.startswith("json_") for code in error_codes):
            return "llm_structured_output"
        return "llm_schema_validation"
    if any(isinstance(item, (ValueError, TypeError)) for item in chain):
        return "llm_structured_output"
    if stage == "internal":
        return "internal"
    return "unknown"


def _validation_metadata(
    error: ValidationError | None,
) -> tuple[int, tuple[str, ...], tuple[str, ...]]:
    if error is None:
        return 0, (), ()
    errors = error.errors(include_url=False, include_input=False, include_context=False)
    return (
        len(errors),
        tuple(safe_validation_field_path(item.get("loc", ())) for item in errors),
        tuple(str(item.get("type", "unknown")) for item in errors),
    )


DEFAULT_LEGAL_REASONER_FAILURE_DIAGNOSTIC_COLLECTOR = (
    LegalReasonerFailureDiagnosticCollector()
)
