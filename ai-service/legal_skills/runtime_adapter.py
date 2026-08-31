"""Pure adapter from SkillWorkflowContext to safe runtime metadata."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from datetime import datetime, timezone
from uuid import uuid4

from .runtime_context import AgentExecutionContext
from .workflow_context import SkillWorkflowContext


class SkillRuntimeAdapterError(ValueError):
    """Raised when a Skill Context cannot produce safe runtime metadata."""


class SkillRuntimeAdapter:
    """Copy immutable identifiers without selecting or executing a Skill."""

    def __init__(
        self,
        *,
        request_id_factory: Callable[[], str] | None = None,
        now_factory: Callable[[], datetime] | None = None,
        workflow_version: str | None = None,
    ) -> None:
        self._request_id_factory = request_id_factory or (
            lambda: str(uuid4())
        )
        self._now_factory = now_factory or (
            lambda: datetime.now(timezone.utc)
        )
        if workflow_version is not None and not workflow_version.strip():
            raise SkillRuntimeAdapterError(
                "workflow_version must be null or non-blank"
            )
        self._workflow_version = workflow_version

    def adapt(
        self,
        skill_context: SkillWorkflowContext,
    ) -> AgentExecutionContext:
        if not isinstance(skill_context, SkillWorkflowContext):
            raise SkillRuntimeAdapterError("INVALID_SKILL_CONTEXT")
        snapshot = _canonical_snapshot(skill_context)
        return AgentExecutionContext(
            request_id=self._request_id_factory(),
            skill_context_id="sc_" + _fingerprint(snapshot),
            skill_id=str(snapshot["skill_id"]),
            skill_version=str(snapshot["skill_version"]),
            workflow_template=str(snapshot["workflow_template"]),
            workflow_version=self._workflow_version,
            created_at=self._now_factory(),
        )


def _canonical_snapshot(
    context: SkillWorkflowContext,
) -> dict[str, str | list[str]]:
    return {
        "skill_id": context.skill_id,
        "skill_version": context.skill_version,
        "skill_name": context.skill_name,
        "contract_types": list(context.contract_types),
        "review_dimensions": list(context.review_dimensions),
        "risk_taxonomy": list(context.risk_taxonomy),
        "legal_scope": list(context.legal_scope),
        "workflow_template": context.workflow_template,
        "output_schema": context.output_schema,
    }


def _fingerprint(snapshot: dict[str, str | list[str]]) -> str:
    encoded = json.dumps(
        snapshot,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
