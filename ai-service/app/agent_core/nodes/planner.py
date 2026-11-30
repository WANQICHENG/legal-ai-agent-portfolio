"""Structured-output planning with code-level capability validation."""

from __future__ import annotations

import json
import logging
from typing import Protocol

from pydantic import ValidationError

from app.agent_core.errors import AgentPlanningError
from app.agent_core.planner_diagnostics import (
    DEFAULT_PLANNER_VALIDATION_DIAGNOSTIC_COLLECTOR,
    PlannerValidationDiagnosticCollector,
)
from app.agent_core.schemas import AgentPlan, AgentRunMode, AgentRuntimeContext, AgentSkillProfile
from app.agent_core.tracing import observe_llm_node

logger = logging.getLogger(__name__)

NEUTRAL_REVIEW_ASSUMPTION = "未提供审查方立场，本次采用双方中立风险视角"


class PlannerLLM(Protocol):
    async def chat_json(self, message: str) -> str: ...


class Planner:
    def __init__(
        self,
        llm_service: PlannerLLM,
        *,
        diagnostic_collector: PlannerValidationDiagnosticCollector | None = None,
    ) -> None:
        self._llm_service = llm_service
        self._diagnostic_collector = (
            diagnostic_collector or DEFAULT_PLANNER_VALIDATION_DIAGNOSTIC_COLLECTOR
        )

    async def plan(
        self,
        *,
        question: str,
        skill_profile: AgentSkillProfile,
        runtime: AgentRuntimeContext,
    ) -> AgentPlan:
        normalized_question = question.strip()
        if not normalized_question:
            raise AgentPlanningError("planner question must not be blank")

        prompt = self._build_prompt(normalized_question, skill_profile, runtime.mode)
        try:
            observation = observe_llm_node(
                logger,
                node="planner",
                run_id=runtime.run_id,
            )
            try:
                raw = await self._llm_service.chat_json(prompt)
            except Exception as exc:
                observation.failure(exc)
                raise
            observation.success()
            plan = AgentPlan.model_validate_json(raw)
        except ValidationError as exc:
            self._diagnostic_collector.record_validation_error(exc)
            raise AgentPlanningError("planner returned an invalid structured plan") from exc
        except (ValueError, TypeError) as exc:
            raise AgentPlanningError("planner returned an invalid structured plan") from exc

        try:
            self._validate_runtime_policy(plan, skill_profile, runtime)
        except AgentPlanningError as exc:
            self._diagnostic_collector.record_policy_error(exc)
            raise
        return self._apply_batch_defaults(plan, runtime.mode)

    @staticmethod
    def _build_prompt(
        question: str,
        skill_profile: AgentSkillProfile,
        mode: AgentRunMode,
    ) -> str:
        schema = AgentPlan.model_json_schema()
        return (
            "你是合同审查执行计划器，只生成工具执行计划，不生成风险结论、法律报告、证据、页码或引文。\n"
            "系统会在工具执行时注入用户和文档权限范围；禁止在计划或工具参数中输出 user_id、"
            "document_id、权限或运行时限制。\n"
            f"运行模式：{mode.value}\n"
            f"允许意图：{sorted(skill_profile.allowed_intents)}\n"
            f"允许工具：{sorted(skill_profile.allowed_tools)}\n"
            f"允许审查维度：{[item.value for item in skill_profile.review_dimensions]}\n"
            f"规划规则：{skill_profile.planner_instructions}\n"
            "当 batch_review 未提供 party_role 时，不得阻塞；party_role 设为 null，"
            "missing_context 加入 party_role，并加入中立审查假设。\n"
            f"用户任务：{question}\n"
            "仅输出符合以下 JSON Schema 的 JSON 对象：\n"
            f"{json.dumps(schema, ensure_ascii=False)}"
        )

    @staticmethod
    def _validate_runtime_policy(
        plan: AgentPlan,
        skill_profile: AgentSkillProfile,
        runtime: AgentRuntimeContext,
    ) -> None:
        if plan.intent not in skill_profile.allowed_intents:
            raise AgentPlanningError("planner intent is not allowed by the skill profile")
        if len(plan.steps) > runtime.max_tool_calls:
            raise AgentPlanningError("planner steps exceed the trusted runtime tool budget")
        disallowed_tools = {
            step.tool for step in plan.steps if step.tool not in skill_profile.allowed_tools
        }
        if disallowed_tools:
            raise AgentPlanningError("planner selected a tool outside the skill allowlist")
        allowed_dimensions = set(skill_profile.review_dimensions)
        if any(dimension not in allowed_dimensions for dimension in plan.review_scope):
            raise AgentPlanningError("planner selected a review dimension outside the skill profile")

    @staticmethod
    def _apply_batch_defaults(plan: AgentPlan, mode: AgentRunMode) -> AgentPlan:
        if mode is not AgentRunMode.BATCH_REVIEW or plan.party_role:
            return plan

        missing_context = list(plan.missing_context)
        if "party_role" not in missing_context:
            missing_context.append("party_role")
        assumptions = list(plan.assumptions)
        if not any("中立" in assumption for assumption in assumptions):
            assumptions.append(NEUTRAL_REVIEW_ASSUMPTION)
        return plan.model_copy(
            update={"missing_context": missing_context, "assumptions": assumptions}
        )
