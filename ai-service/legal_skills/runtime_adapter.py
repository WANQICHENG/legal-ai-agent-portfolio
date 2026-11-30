"""Pure adapter from SkillWorkflowContext to safe runtime metadata."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from datetime import datetime, timezone
from uuid import uuid4

from .runtime_context import AgentExecutionContext
from .review_mode import ResolvedReviewMode, ReviewModeResolver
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
        *,
        resolved_review_mode: ResolvedReviewMode | None = None,
        review_mode_resolver: ReviewModeResolver | None = None,
    ) -> AgentExecutionContext:
        if not isinstance(skill_context, SkillWorkflowContext):
            raise SkillRuntimeAdapterError("INVALID_SKILL_CONTEXT")
        review_execution_policy = None
        if resolved_review_mode is not None:
            if not isinstance(review_mode_resolver, ReviewModeResolver):
                raise SkillRuntimeAdapterError("REVIEW_MODE_RESOLVER_REQUIRED")
            review_execution_policy = review_mode_resolver.compose(
                skill_context.professional_policy,
                resolved_review_mode,
            )
        snapshot = _canonical_snapshot(skill_context)
        if review_execution_policy is not None:
            snapshot["review_execution_policy"] = review_execution_policy.to_dict()
        return AgentExecutionContext(
            request_id=self._request_id_factory(),
            skill_context_id="sc_" + _fingerprint(snapshot),
            skill_id=str(snapshot["skill_id"]),
            skill_version=str(snapshot["skill_version"]),
            workflow_template=str(snapshot["workflow_template"]),
            workflow_version=self._workflow_version,
            created_at=self._now_factory(),
            professional_policy=skill_context.professional_policy,
            review_execution_policy=review_execution_policy,
        )


def _canonical_snapshot(
    context: SkillWorkflowContext,
) -> dict[str, object]:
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
        "professional_policy": context.professional_policy.to_dict(),
    }


def _fingerprint(snapshot: dict[str, object]) -> str:
    encoded = json.dumps(
        snapshot,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
