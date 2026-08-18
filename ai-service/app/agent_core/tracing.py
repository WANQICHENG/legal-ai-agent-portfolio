"""Safe execution traces that intentionally exclude private reasoning data."""

from __future__ import annotations

from time import perf_counter

from pydantic import BaseModel, ConfigDict, Field


class NodeTrace(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    node: str
    status: str
    duration_ms: float = Field(ge=0)
    summary: str


class ToolTrace(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    tool: str
    duration_ms: float = Field(ge=0)
    success: bool
    result_count: int = Field(ge=0)
    error_code: str | None = None


def trace_started() -> float:
    return perf_counter()


def elapsed_ms(started_at: float) -> float:
    return max(0.0, (perf_counter() - started_at) * 1000)
