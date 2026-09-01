from __future__ import annotations

import json
import unittest
from dataclasses import asdict

from app.agent_core.errors import AgentPlanningError
from app.agent_core.nodes.planner import Planner
from app.agent_core.planner_diagnostics import PlannerValidationDiagnosticCollector
from app.agent_core.profiles import COMMERCIAL_LEGAL_REVIEW_PROFILE
from app.agent_core.schemas import AgentRunMode, AgentRuntimeContext
from app.agent_core.trace_context import TraceContext
from app.schemas.agent_skill import AgentSkillChatResponse


class FakeLLM:
    def __init__(self, response: dict[str, object]) -> None:
        self._response = response

    async def chat_json(
        self, message: str, *, max_tokens: int = 4096, timeout_seconds: float = 60.0
    ) -> str:
        return json.dumps(self._response)


def runtime() -> AgentRuntimeContext:
    return AgentRuntimeContext(
        run_id="run-diagnostic",
        user_id=1,
        document_id="document-1",
        skill="commercial-legal.review",
        mode=AgentRunMode.BATCH_REVIEW,
    )


def valid_plan() -> dict[str, object]:
    return {
        "intent": "contract_review",
        "party_role": None,
        "jurisdiction": "China",
        "review_scope": ["payment"],
        "assumptions": [],
        "missing_context": [],
        "steps": [{"tool": "contract_metadata", "purpose": "confirm metadata"}],
    }


class PlannerValidationDiagnosticsTest(unittest.IsolatedAsyncioTestCase):
    async def test_valid_plan_creates_no_diagnostic_event(self) -> None:
        collector = PlannerValidationDiagnosticCollector()
        plan = await Planner(
            FakeLLM(valid_plan()), diagnostic_collector=collector
        ).plan(
            question="Review payment terms",
            skill_profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
            runtime=runtime(),
        )

        self.assertEqual(plan.intent, "contract_review")
        self.assertEqual(collector.events(), ())

    async def test_missing_field_records_event_and_preserves_exception(self) -> None:
        invalid = valid_plan()
        invalid.pop("jurisdiction")
        collector = PlannerValidationDiagnosticCollector()

        with self.assertRaisesRegex(
            AgentPlanningError, "planner returned an invalid structured plan"
        ):
            await Planner(FakeLLM(invalid), diagnostic_collector=collector).plan(
                question="Review payment terms",
                skill_profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
                runtime=runtime(),
            )

        event = collector.events()[0]
        self.assertEqual(event.event_type, "planner_validation_failure")
        self.assertEqual(event.component, "planner")
        self.assertEqual(event.validation_type, "missing_field")
        self.assertEqual(event.field_path, "plan.jurisdiction")
        self.assertEqual(event.rule, "required")
        self.assertEqual(event.error_count, 1)

    async def test_diagnostic_excludes_sensitive_input_and_raw_output(self) -> None:
        sensitive_question = "USER_QUESTION_SECRET"
        sensitive_contract = "CONTRACT_TEXT_SECRET"
        invalid = valid_plan()
        invalid.pop("jurisdiction")
        invalid["assumptions"] = [sensitive_contract]
        collector = PlannerValidationDiagnosticCollector()

        with self.assertLogs("app.agent_core.planner_diagnostics", level="WARNING") as logs:
            with self.assertRaises(AgentPlanningError):
                await Planner(FakeLLM(invalid), diagnostic_collector=collector).plan(
                    question=sensitive_question,
                    skill_profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
                    runtime=runtime(),
                )

        safe_output = json.dumps(asdict(collector.events()[0])) + "\n" + "\n".join(logs.output)
        self.assertNotIn(sensitive_question, safe_output)
        self.assertNotIn(sensitive_contract, safe_output)
        self.assertNotIn("prompt", safe_output)
        self.assertNotIn("llm_response", safe_output)

    async def test_policy_failure_records_safe_rule_and_preserves_exception(self) -> None:
        collector = PlannerValidationDiagnosticCollector()
        restricted = COMMERCIAL_LEGAL_REVIEW_PROFILE.model_copy(
            update={"allowed_tools": frozenset({"contract_evidence_search"})}
        )

        with self.assertRaisesRegex(
            AgentPlanningError, "planner selected a tool outside the skill allowlist"
        ):
            await Planner(FakeLLM(valid_plan()), diagnostic_collector=collector).plan(
                question="Review payment terms",
                skill_profile=restricted,
                runtime=runtime(),
            )

        event = collector.events()[0]
        self.assertEqual(event.validation_type, "policy_validation")
        self.assertEqual(event.field_path, "plan")
        self.assertEqual(event.rule, "tool_allowlist")

    def test_trace_context_is_internal_and_response_schema_is_unchanged(self) -> None:
        context = TraceContext(
            trace_id="trace-1",
            run_id="run-1",
            node_name="planner",
            status="failed",
        )

        self.assertIsNone(context.latency_ms)
        self.assertEqual(
            tuple(AgentSkillChatResponse.model_fields),
            ("skill", "analysis", "sources"),
        )


if __name__ == "__main__":
    unittest.main()
