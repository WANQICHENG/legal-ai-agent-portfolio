from __future__ import annotations

import json
import unittest

import httpx
from openai import APIConnectionError

from app.agent_core.errors import AgentCoreExecutionError
from app.agent_core.nodes.legal_reasoner import LegalReasoner
from app.agent_core.nodes.planner import Planner
from app.agent_core.nodes.verifier import SemanticVerifier
from app.agent_core.profiles import COMMERCIAL_LEGAL_REVIEW_PROFILE
from app.agent_core.runner import AgentCoreRunner
from app.agent_core.schemas import (
    AgentPlan,
    AgentRuntimeContext,
    CandidateRiskIssue,
    EvidenceEntry,
)
from app.agent_core.state import AgentState, create_agent_state
from app.schemas.agent_skill import AgentSkillChatResponse
from app.schemas.evidence import ContractEvidence

SENSITIVE_QUESTION = "SENSITIVE_PROMPT_TEXT"
SENSITIVE_QUOTE = "SENSITIVE_EVIDENCE_QUOTE"
SENSITIVE_DOCUMENT_ID = "SENSITIVE_DOCUMENT_ID"
SENSITIVE_RESPONSE = "SENSITIVE_LLM_RESPONSE"


class TransportFailingLLM:
    def __init__(self) -> None:
        self.calls = 0
        self.failure = APIConnectionError(
            request=httpx.Request(
                "POST",
                "https://api.deepseek.com/chat/completions",
            )
        )

    async def chat_json(
        self, message: str, *, max_tokens: int = 4096, timeout_seconds: float = 60.0
    ) -> str:
        self.calls += 1
        raise self.failure


class SuccessfulPlannerLLM:
    def __init__(self) -> None:
        self.calls = 0

    async def chat_json(
        self, message: str, *, max_tokens: int = 4096, timeout_seconds: float = 60.0
    ) -> str:
        self.calls += 1
        return json.dumps(
            {
                "intent": "contract_review",
                "party_role": None,
                "jurisdiction": SENSITIVE_RESPONSE,
                "review_scope": ["payment"],
                "assumptions": [],
                "missing_context": [],
                "steps": [],
            }
        )


class TransportFailingGraph:
    def __init__(self) -> None:
        self.failure = APIConnectionError(
            request=httpx.Request(
                "POST",
                "https://api.deepseek.com/chat/completions",
            )
        )

    async def ainvoke(self, input: AgentState) -> dict[str, object]:
        raise self.failure


def runtime(run_id: str) -> AgentRuntimeContext:
    return AgentRuntimeContext(
        run_id=run_id,
        user_id=1,
        document_id=SENSITIVE_DOCUMENT_ID,
        skill="commercial-legal.review",
    )


def reasoner_state() -> AgentState:
    state = create_agent_state(
        runtime=runtime("reasoner-observe-run"),
        question=SENSITIVE_QUESTION,
        skill_profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
    )
    state["plan"] = AgentPlan.model_validate(
        {
            "intent": "contract_review",
            "party_role": None,
            "jurisdiction": "CN",
            "review_scope": ["payment"],
            "assumptions": [],
            "missing_context": [],
            "steps": [],
        }
    )
    state["evidence_pool"] = [
        EvidenceEntry(
            evidence_id="E1",
            evidence=ContractEvidence(
                document_id=SENSITIVE_DOCUMENT_ID,
                filename="private-contract.pdf",
                page=1,
                chunk_index=0,
                quote=SENSITIVE_QUOTE,
            ),
        )
    ]
    return state


def verifier_state() -> AgentState:
    state = reasoner_state()
    state["runtime"] = runtime("verifier-observe-run")
    state["candidate_issues"] = [
        CandidateRiskIssue(
            candidate_id="R1",
            clause="Payment",
            risk="Long payment period",
            severity="medium",
            evidence_ids=["E1"],
            suggestion="Shorten the period",
        )
    ]
    return state


class LLMFailureObservabilityTest(unittest.IsolatedAsyncioTestCase):
    def assert_safe_failure_log(
        self,
        logs: list[str],
        *,
        node: str,
        run_id: str,
    ) -> None:
        output = "\n".join(logs)
        self.assertIn("event=start", output)
        self.assertIn(f"FAILED_NODE={node}", output)
        self.assertIn(f"run_id={run_id}", output)
        self.assertIn("exception_class=APIConnectionError", output)
        self.assertIn("exception_category=llm_transport", output)
        self.assertIn("duration_ms=", output)
        self.assertNotIn(SENSITIVE_QUESTION, output)
        self.assertNotIn(SENSITIVE_QUOTE, output)
        self.assertNotIn(SENSITIVE_DOCUMENT_ID, output)
        self.assertNotIn("api.deepseek.com", output)

    async def test_planner_transport_failure_identifies_planner_once(self) -> None:
        llm = TransportFailingLLM()
        with self.assertLogs(
            "app.agent_core.nodes.planner",
            level="INFO",
        ) as captured:
            with self.assertRaises(APIConnectionError) as raised:
                await Planner(llm).plan(
                    question=SENSITIVE_QUESTION,
                    skill_profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
                    runtime=runtime("planner-observe-run"),
                )

        self.assertIs(raised.exception, llm.failure)
        self.assertEqual(llm.calls, 1)
        self.assert_safe_failure_log(
            captured.output,
            node="planner",
            run_id="planner-observe-run",
        )

    async def test_reasoner_transport_failure_identifies_reasoner_once(self) -> None:
        llm = TransportFailingLLM()
        with self.assertLogs(
            "app.agent_core.nodes.legal_reasoner",
            level="INFO",
        ) as captured:
            with self.assertRaises(APIConnectionError) as raised:
                await LegalReasoner(llm).reason(reasoner_state())

        self.assertIs(raised.exception, llm.failure)
        self.assertEqual(llm.calls, 1)
        self.assert_safe_failure_log(
            captured.output,
            node="legal_reasoner",
            run_id="reasoner-observe-run",
        )

    async def test_verifier_transport_failure_identifies_verifier_once(self) -> None:
        llm = TransportFailingLLM()
        with self.assertLogs(
            "app.agent_core.nodes.verifier",
            level="INFO",
        ) as captured:
            with self.assertRaises(APIConnectionError) as raised:
                await SemanticVerifier(llm).verify(verifier_state())

        self.assertIs(raised.exception, llm.failure)
        self.assertEqual(llm.calls, 1)
        self.assert_safe_failure_log(
            captured.output,
            node="semantic_verifier",
            run_id="verifier-observe-run",
        )

    async def test_success_path_logs_success_and_keeps_result(self) -> None:
        llm = SuccessfulPlannerLLM()
        with self.assertLogs(
            "app.agent_core.nodes.planner",
            level="INFO",
        ) as captured:
            plan = await Planner(llm).plan(
                question="Review payment",
                skill_profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
                runtime=runtime("planner-success-run"),
            )

        output = "\n".join(captured.output)
        self.assertEqual(plan.intent, "contract_review")
        self.assertEqual(llm.calls, 1)
        self.assertIn("event=start", output)
        self.assertIn("event=success", output)
        self.assertNotIn("FAILED_NODE", output)
        self.assertNotIn(SENSITIVE_RESPONSE, output)

    async def test_runner_safe_failure_path_still_wraps_transport(self) -> None:
        graph = TransportFailingGraph()
        runner = AgentCoreRunner(graph, run_id_factory=lambda: "runner-failure-run")

        with self.assertLogs("app.agent_core.runner", level="ERROR"):
            with self.assertRaises(AgentCoreExecutionError) as raised:
                await runner.run(
                    user_id=1,
                    document_id="doc-A",
                    question="Review contract",
                )

        self.assertEqual(str(raised.exception), "Agent Core execution failed")
        self.assertIs(raised.exception.__cause__, graph.failure)

    async def test_public_agent_skill_response_schema_is_unchanged(self) -> None:
        self.assertEqual(
            set(AgentSkillChatResponse.model_fields),
            {"skill", "analysis", "sources"},
        )


if __name__ == "__main__":
    unittest.main()
