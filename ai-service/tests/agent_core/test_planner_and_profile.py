from __future__ import annotations

import json
import unittest

from app.agent_core.errors import AgentPlanningError
from app.agent_core.nodes.planner import Planner
from app.agent_core.profiles import COMMERCIAL_LEGAL_REVIEW_PROFILE
from app.agent_core.schemas import AgentRunMode, AgentRuntimeContext, ReviewDimension


def runtime(*, max_tool_calls: int = 8, mode: AgentRunMode = AgentRunMode.BATCH_REVIEW) -> AgentRuntimeContext:
    return AgentRuntimeContext(
        run_id="run-planner",
        user_id=4242,
        document_id="doc-secret-A",
        skill="commercial-legal.review",
        mode=mode,
        max_tool_calls=max_tool_calls,
    )


def valid_plan(**updates: object) -> dict[str, object]:
    plan: dict[str, object] = {
        "intent": "contract_review",
        "party_role": "甲方",
        "jurisdiction": "中国",
        "review_scope": ["payment", "liability"],
        "assumptions": [],
        "missing_context": [],
        "steps": [
            {
                "tool": "contract_metadata",
                "purpose": "确认合同元数据",
            },
            {
                "tool": "contract_evidence_search",
                "purpose": "检索付款和责任条款",
                "query": "付款期限 违约责任",
                "top_k": 5,
            },
        ],
    }
    plan.update(updates)
    return plan


class FakeLLM:
    def __init__(self, response: dict[str, object] | str) -> None:
        self.response = response
        self.messages: list[str] = []

    async def chat_json(
        self, message: str, *, max_tokens: int = 4096, timeout_seconds: float = 60.0
    ) -> str:
        self.messages.append(message)
        if isinstance(self.response, str):
            return self.response
        return json.dumps(self.response, ensure_ascii=False)


class CommercialLegalReviewProfileTest(unittest.TestCase):
    def test_profile_has_exact_phase_capabilities(self) -> None:
        profile = COMMERCIAL_LEGAL_REVIEW_PROFILE

        self.assertEqual(profile.name, "commercial-legal.review")
        self.assertEqual(
            profile.allowed_tools,
            frozenset({"contract_evidence_search", "contract_metadata"}),
        )
        self.assertEqual(profile.allowed_intents, frozenset({"contract_review"}))
        self.assertEqual(
            profile.review_dimensions,
            (
                ReviewDimension.SERVICE_SCOPE,
                ReviewDimension.PAYMENT,
                ReviewDimension.TERM,
                ReviewDimension.RENEWAL,
                ReviewDimension.TERMINATION,
                ReviewDimension.LIABILITY,
            ),
        )


class PlannerTest(unittest.IsolatedAsyncioTestCase):
    async def test_valid_structured_output_parses_to_agent_plan(self) -> None:
        llm = FakeLLM(valid_plan())

        plan = await Planner(llm).plan(
            question="分析付款和违约责任",
            skill_profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
            runtime=runtime(),
        )

        self.assertEqual(plan.intent, "contract_review")
        self.assertEqual(plan.steps[1].tool, "contract_evidence_search")
        self.assertEqual(plan.steps[1].top_k, 5)  # type: ignore[union-attr]
        self.assertEqual(len(llm.messages), 1)

    async def test_prompt_excludes_runtime_scope_values(self) -> None:
        llm = FakeLLM(valid_plan())
        await Planner(llm).plan(
            question="分析合同",
            skill_profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
            runtime=runtime(),
        )

        prompt = llm.messages[0]
        self.assertNotIn("doc-secret-A", prompt)
        self.assertNotIn("4242", prompt)
        self.assertIn("batch_review", prompt)
        self.assertIn("contract_evidence_search", prompt)

    async def test_unknown_tool_is_rejected_as_invalid_structured_output(self) -> None:
        plan_data = valid_plan(
            steps=[{"tool": "filesystem", "purpose": "读取任意文件"}]
        )
        with self.assertRaises(AgentPlanningError):
            await Planner(FakeLLM(plan_data)).plan(
                question="分析合同",
                skill_profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
                runtime=runtime(),
            )

    async def test_tool_outside_profile_allowlist_is_rejected(self) -> None:
        restricted = COMMERCIAL_LEGAL_REVIEW_PROFILE.model_copy(
            update={"allowed_tools": frozenset({"contract_evidence_search"})}
        )
        with self.assertRaises(AgentPlanningError):
            await Planner(FakeLLM(valid_plan())).plan(
                question="分析合同",
                skill_profile=restricted,
                runtime=runtime(),
            )

    async def test_steps_over_runtime_budget_are_rejected(self) -> None:
        with self.assertRaises(AgentPlanningError):
            await Planner(FakeLLM(valid_plan())).plan(
                question="分析合同",
                skill_profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
                runtime=runtime(max_tool_calls=1),
            )

    async def test_review_dimension_outside_profile_is_rejected(self) -> None:
        with self.assertRaises(AgentPlanningError):
            await Planner(FakeLLM(valid_plan(review_scope=["other"]))).plan(
                question="分析合同",
                skill_profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
                runtime=runtime(),
            )

    async def test_invalid_json_is_rejected(self) -> None:
        with self.assertRaises(AgentPlanningError):
            await Planner(FakeLLM("not-json")).plan(
                question="分析合同",
                skill_profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
                runtime=runtime(),
            )

    async def test_batch_mode_adds_missing_party_role_and_neutral_assumption(self) -> None:
        plan_data = valid_plan(
            party_role=None,
            missing_context=[],
            assumptions=[],
        )

        plan = await Planner(FakeLLM(plan_data)).plan(
            question="分析这份合同风险",
            skill_profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
            runtime=runtime(),
        )

        self.assertIsNone(plan.party_role)
        self.assertIn("party_role", plan.missing_context)
        self.assertTrue(any("中立" in item for item in plan.assumptions))

    async def test_interactive_mode_is_only_a_capability_flag(self) -> None:
        plan = await Planner(FakeLLM(valid_plan(party_role=None))).plan(
            question="分析这份合同风险",
            skill_profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
            runtime=runtime(mode=AgentRunMode.INTERACTIVE),
        )

        self.assertNotIn("party_role", plan.missing_context)


if __name__ == "__main__":
    unittest.main()
