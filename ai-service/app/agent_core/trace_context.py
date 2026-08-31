"""Minimal future-facing trace context interface."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TraceContext:
    trace_id: str
    run_id: str
    node_name: str
    status: str
    latency_ms: float | None = None
    skill_context_id: str | None = None
    skill_id: str | None = None
    skill_version: str | None = None
