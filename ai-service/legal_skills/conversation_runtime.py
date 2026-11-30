"""Restore trusted Skill runtime metadata for a fresh conversation turn."""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum
from uuid import UUID

from .finding_memory import FindingMemoryContext
from .product_integration import (
    SCENE_SKILL_VERSION,
    ProductReviewSelection,
    resolve_product_review,
)
from .runtime_context import AgentExecutionContext


class ConversationRuntimeCode(StrEnum):
    INVALID_CONVERSATION_ID = "INVALID_CONVERSATION_ID"
    INVALID_AGENT_RUN_ID = "INVALID_AGENT_RUN_ID"
    SKILL_VERSION_MISMATCH = "SKILL_VERSION_MISMATCH"
    PROFESSIONAL_SKILL_REQUIRED = "PROFESSIONAL_SKILL_REQUIRED"


class ConversationRuntimeError(ValueError):
    def __init__(self, code: ConversationRuntimeCode) -> None:
        self.code = code
        super().__init__(code.value)


@dataclass(frozen=True, slots=True)
class ConversationContext:
    """Pinned identifiers only; never transcript, prompt, or Agent state."""

    conversation_id: str
    agent_run_id: str
    skill_id: str
    skill_version: str
    review_mode: str
    focus_dimensions: tuple[str, ...] = ()
    custom_topics: tuple[str, ...] = ()
    finding_memory: FindingMemoryContext = FindingMemoryContext()


@dataclass(frozen=True, slots=True)
class ConversationRuntimeSelection:
    product_selection: ProductReviewSelection
    execution_context: AgentExecutionContext


class ConversationRuntimeAdapter:
    """Resolve a pinned conversation selection into fresh execution metadata."""

    def adapt(
        self,
        context: ConversationContext,
    ) -> ConversationRuntimeSelection:
        _require_uuid(
            context.conversation_id,
            ConversationRuntimeCode.INVALID_CONVERSATION_ID,
        )
        _require_uuid(
            context.agent_run_id,
            ConversationRuntimeCode.INVALID_AGENT_RUN_ID,
        )
        if context.skill_version != SCENE_SKILL_VERSION:
            raise ConversationRuntimeError(
                ConversationRuntimeCode.SKILL_VERSION_MISMATCH
            )

        selection = resolve_product_review(
            skill_id=context.skill_id,
            review_mode=context.review_mode,
            focus_dimensions=context.focus_dimensions,
            custom_topics=context.custom_topics,
        )
        execution_context = selection.execution_context
        if execution_context is None:
            raise ConversationRuntimeError(
                ConversationRuntimeCode.PROFESSIONAL_SKILL_REQUIRED
            )
        if execution_context.skill_version != context.skill_version:
            raise ConversationRuntimeError(
                ConversationRuntimeCode.SKILL_VERSION_MISMATCH
            )

        # AgentCoreRunner already uses AgentExecutionContext.request_id as run_id.
        # Replacing this content-free field binds the persisted turn to the run
        # without restoring AgentState or adding history to graph input.
        bound_context = replace(
            execution_context,
            request_id=context.agent_run_id,
            finding_memory_context=context.finding_memory,
        )
        return ConversationRuntimeSelection(
            product_selection=selection,
            execution_context=bound_context,
        )


def _require_uuid(value: str, code: ConversationRuntimeCode) -> None:
    try:
        UUID(value)
    except (TypeError, ValueError, AttributeError) as exc:
        raise ConversationRuntimeError(code) from exc
