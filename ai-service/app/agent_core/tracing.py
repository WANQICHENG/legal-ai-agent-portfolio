"""Safe execution traces that intentionally exclude private reasoning data."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from time import perf_counter

from openai import APIConnectionError, APIStatusError, APITimeoutError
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


@dataclass(frozen=True)
class LLMNodeObservation:
    """Safe lifecycle logger for one LLM call inside an Agent node."""

    logger: logging.Logger
    node: str
    run_id: str
    started_at: float

    def success(self) -> None:
        self.logger.info(
            "Agent LLM node lifecycle "
            "(event=success, node=%s, run_id=%s, duration_ms=%.2f)",
            self.node,
            self.run_id,
            elapsed_ms(self.started_at),
        )

    def failure(self, exc: BaseException) -> None:
        self.logger.warning(
            "Agent LLM node lifecycle "
            "(event=failure, FAILED_NODE=%s, run_id=%s, duration_ms=%.2f, "
            "exception_class=%s, exception_category=%s)",
            self.node,
            self.run_id,
            elapsed_ms(self.started_at),
            type(exc).__name__,
            safe_exception_category(exc),
        )


def observe_llm_node(
    logger: logging.Logger,
    *,
    node: str,
    run_id: str,
) -> LLMNodeObservation:
    started_at = trace_started()
    logger.info(
        "Agent LLM node lifecycle (event=start, node=%s, run_id=%s)",
        node,
        run_id,
    )
    return LLMNodeObservation(
        logger=logger,
        node=node,
        run_id=run_id,
        started_at=started_at,
    )


def safe_exception_category(exc: BaseException) -> str:
    """Classify failures without serializing messages, prompts, or request data."""

    if isinstance(exc, APITimeoutError):
        return "llm_timeout"
    if isinstance(exc, APIConnectionError):
        return "llm_transport"
    if isinstance(exc, APIStatusError):
        return "llm_provider_status"
    if isinstance(exc, (ValueError, TypeError)):
        return "structured_output"
    if type(exc).__name__.startswith("Agent"):
        return "agent_node"
    return "unexpected"
