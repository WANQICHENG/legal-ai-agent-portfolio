"""Deterministic Legal Skill selection for contract-review plans."""

from __future__ import annotations

from typing import Any

from app.agent_core.errors import AgentSkillIntegrationError
from app.agent_core.schemas import ReviewDimension
from app.agent_core.state import AgentState
from app.agent_core.tracing import NodeTrace, elapsed_ms, trace_started

SUPPORTED_SKILLS = frozenset(
    {"payment_review", "renewal_review", "breach_review"}
)

_QUESTION_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("payment_review", ("付款", "支付", "价款", "payment")),
    ("renewal_review", ("自动续期", "自动续约", "续约", "renewal")),
    ("breach_review", ("违约责任", "违约金", "赔偿", "breach", "liability")),
)

_SCOPE_RULES: tuple[tuple[ReviewDimension, str], ...] = (
    (ReviewDimension.PAYMENT, "payment_review"),
    (ReviewDimension.RENEWAL, "renewal_review"),
    (ReviewDimension.LIABILITY, "breach_review"),
)


class SkillSelectionNode:
    """Choose one bounded Skill without an LLM or external side effect."""

    async def select(self, state: AgentState) -> dict[str, Any]:
        started_at = trace_started()
        plan = state["plan"]
        if plan is None:
            raise AgentSkillIntegrationError(
                "skill selection requires an AgentPlan"
            )

        selected_skill: str | None = None
        selection_source = "none"
        if plan.intent == "contract_review":
            normalized_question = state["question"].casefold()
            for skill_id, keywords in _QUESTION_RULES:
                if any(keyword.casefold() in normalized_question for keyword in keywords):
                    selected_skill = skill_id
                    selection_source = "question_intent"
                    break
            if selected_skill is None:
                scopes = set(plan.review_scope)
                for dimension, skill_id in _SCOPE_RULES:
                    if dimension in scopes:
                        selected_skill = skill_id
                        selection_source = "review_scope"
                        break

        if selected_skill is not None and selected_skill not in SUPPORTED_SKILLS:
            raise AgentSkillIntegrationError("selected legal skill is not supported")

        return {
            "selected_skill": selected_skill,
            "node_trace": [
                *state["node_trace"],
                NodeTrace(
                    node="skill_selection",
                    status="success" if selected_skill else "skipped",
                    duration_ms=elapsed_ms(started_at),
                    summary=(
                        f"selected_skill={selected_skill or 'none'}, "
                        f"source={selection_source}"
                    ),
                ),
            ],
        }
