"""Content-free Planner validation diagnostics."""

from __future__ import annotations

import logging
from collections import deque
from dataclasses import dataclass
from datetime import UTC, datetime
from threading import RLock
from typing import Literal

from pydantic import ValidationError

from app.agent_core.errors import AgentPlanningError

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class PlannerValidationDiagnosticEvent:
    event_type: Literal["planner_validation_failure"]
    component: Literal["planner"]
    validation_type: str
    field_path: str
    rule: str
    error_count: int
    timestamp: str


class PlannerValidationDiagnosticCollector:
    """Records bounded, content-free Planner validation metadata."""

    def __init__(self, max_events: int = 100) -> None:
        self._events: deque[PlannerValidationDiagnosticEvent] = deque(maxlen=max_events)
        self._lock = RLock()

    def record_validation_error(self, error: ValidationError) -> None:
        try:
            errors = error.errors(include_url=False)
            first = errors[0] if errors else {}
            error_type = str(first.get("type", ""))
            validation_type, rule = _classify(error_type)
            location = first.get("loc", ())
            field_path = _field_path(location)
            self._record(validation_type, field_path, rule, len(errors))
        except Exception:
            logger.error("planner_validation_diagnostic_recording_failed")

    def record_policy_error(self, error: AgentPlanningError) -> None:
        try:
            rules = {
                "planner intent is not allowed by the skill profile": "intent_allowlist",
                "planner steps exceed the trusted runtime tool budget": "tool_budget",
                "planner selected a tool outside the skill allowlist": "tool_allowlist",
                "planner selected a review dimension outside the skill profile": "dimension_allowlist",
            }
            self._record("policy_validation", "plan", rules.get(str(error), "runtime_policy"), 1)
        except Exception:
            logger.error("planner_validation_diagnostic_recording_failed")

    def events(self) -> tuple[PlannerValidationDiagnosticEvent, ...]:
        with self._lock:
            return tuple(self._events)

    def _record(self, validation_type: str, field_path: str, rule: str, error_count: int) -> None:
        event = PlannerValidationDiagnosticEvent(
            event_type="planner_validation_failure",
            component="planner",
            validation_type=validation_type,
            field_path=field_path,
            rule=rule,
            error_count=error_count,
            timestamp=datetime.now(UTC).isoformat(),
        )
        with self._lock:
            self._events.append(event)
        logger.warning(
            "planner_validation_failure component=%s validation_type=%s field_path=%s rule=%s error_count=%d",
            event.component, event.validation_type, event.field_path, event.rule, event.error_count,
        )


def _classify(error_type: str) -> tuple[str, str]:
    if error_type == "missing":
        return "missing_field", "required"
    if error_type.startswith("json_"):
        return "invalid_structure", "json_parse"
    if "type" in error_type:
        return "invalid_type", "type_check"
    return "schema_validation", "schema_check"


def _field_path(location: object) -> str:
    if not isinstance(location, tuple) or not location:
        return "plan"
    path = "plan"
    for part in location:
        path += f"[{part}]" if isinstance(part, int) else f".{part}"
    return path


DEFAULT_PLANNER_VALIDATION_DIAGNOSTIC_COLLECTOR = PlannerValidationDiagnosticCollector()
