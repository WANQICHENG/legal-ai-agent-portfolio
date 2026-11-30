from __future__ import annotations

import json
import unittest
from typing import Any

import httpx
from openai import APIConnectionError

from app.agent_core.errors import AgentCoreExecutionError
from app.agent_core.execution_trace import AgentExecutionTraceStore
from app.agent_core.runner import AgentCoreRunner
from app.agent_core.tools.contract_metadata import ContractMetadata
from app.schemas.agent_skill import AgentSkillChatResponse
from app.schemas.evidence import ContractEvidence

SENSITIVE_QUESTION = "SENSITIVE_USER_QUESTION"
SENSITIVE_DOCUMENT = "SENSITIVE_DOCUMENT_ID"
SENSITIVE_QUOTE = "SENSITIVE_CONTRACT_QUOTE"
SENSITIVE_EXCEPTION = "SENSITIVE_EXCEPTION_MESSAGE"


class ScriptedLLM:
    def __init__(self, responses: list[dict[str, object] | BaseException]) -> None:
        self._responses = list(responses)

    async def chat_json(
        self, message: str, *, max_tokens: int = 4096, timeout_seconds: float = 60.0
    ) -> str:
        response = self._responses.pop(0)
        if isinstance(response, BaseException):
            raise response
        return json.dumps(response, ensure_ascii=False)


class FakeRetriever:
    def search_evidence(self, **kwargs: Any) -> list[ContractEvidence]:
        return [
            ContractEvidence(
                document_id=kwargs["document_id"],
                filename="private-contract.pdf",
                page=2,
                chunk_index=1,
                quote=SENSITIVE_QUOTE,
            )
        ]


class FakeMetadataProvider:
    def get_metadata(self, *, user_id: str, document_id: str) -> ContractMetadata:
        return ContractMetadata(
            document_id=document_id,
            filename="private-contract.pdf",
            file_type="pdf",
            chunk_count=1,
            available_pages=[2],
        )


def planner_response() -> dict[str, object]:
    return {
        "intent": "contract_review",
        "party_role": None,
        "jurisdiction": "中国",
        "review_scope": ["payment"],
        "assumptions": [],
        "missing_context": [],
        "steps": [
            {
                "tool": "contract_evidence_search",
                "purpose": "检索付款条款",
                "query": "付款期限",
                "top_k": 5,
            }
        ],
    }


def reasoner_response() -> dict[str, object]:
    return {
        "issues": [
            {
                "clause": "付款条款",
                "risk": "付款期限较长",
                "severity": "medium",
                "evidence_ids": ["E1"],
                "suggestion": "建议缩短付款期限",
                "risk_category": "PAYMENT_RISK",
            }
        ]
    }


def verifier_response() -> dict[str, object]:
    return {
        "candidate_id": "R1",
        "status": "supported",
        "supported_evidence_ids": ["E1"],
        "reason_code": "evidence_directly_supports_claim",
        "retry_queries": [],
    }


def transport_failure() -> APIConnectionError:
    failure = APIConnectionError(
        request=httpx.Request(
            "POST",
            "https://api.deepseek.com/chat/completions",
        )
    )
    failure.args = (SENSITIVE_EXCEPTION,)
    return failure


def build_runner(
    responses: list[dict[str, object] | BaseException],
    *,
    run_id: str,
) -> tuple[AgentCoreRunner, AgentExecutionTraceStore]:
    trace_store = AgentExecutionTraceStore()
    runner = AgentCoreRunner.from_services(
        retriever=FakeRetriever(),  # type: ignore[arg-type]
        llm_service=ScriptedLLM(responses),  # type: ignore[arg-type]
        metadata_provider=FakeMetadataProvider(),
        run_id_factory=lambda: run_id,
        execution_trace_store=trace_store,
    )
    return runner, trace_store


async def run(runner: AgentCoreRunner) -> None:
    await runner.run(
        user_id=1,
        document_id=SENSITIVE_DOCUMENT,
        question=SENSITIVE_QUESTION,
    )


class ExecutionTraceTest(unittest.IsolatedAsyncioTestCase):
    async def test_successful_run_produces_complete_trace(self) -> None:
        runner, store = build_runner(
            [planner_response(), reasoner_response(), verifier_response()],
            run_id="trace-success",
        )

        await run(runner)

        trace = store.get("trace-success")
        self.assertIsNotNone(trace)
        assert trace is not None
        self.assertEqual(trace.status, "success")
        self.assertIsNotNone(trace.end_time)
        self.assertIsNotNone(trace.duration_ms)
        assert trace.duration_ms is not None
        self.assertGreaterEqual(trace.duration_ms, 0)
        self.assertEqual(
            [node.node_name for node in trace.nodes],
            [
                "planner",
                "skill_selection",
                "skill_execution",
                "legal_reasoner",
                "verifier",
            ],
        )
        self.assertTrue(all(node.status == "success" for node in trace.nodes))
        self.assertTrue(all(node.error_category is None for node in trace.nodes))
        self.assertTrue(
            all(node.end_time >= node.start_time for node in trace.nodes)
        )

    async def test_planner_failure_is_traced(self) -> None:
        failure = transport_failure()
        runner, store = build_runner([failure], run_id="trace-planner-failure")

        with self.assertRaises(AgentCoreExecutionError) as raised:
            await run(runner)

        self.assertIs(raised.exception.__cause__, failure)
        trace = store.get("trace-planner-failure")
        self.assertIsNotNone(trace)
        assert trace is not None
        self.assertEqual(trace.status, "failed")
        self.assertEqual(
            [(node.node_name, node.status) for node in trace.nodes],
            [("planner", "failed")],
        )
        self.assertEqual(trace.nodes[-1].error_category, "LLM_ERROR")

    async def test_reasoner_failure_is_traced(self) -> None:
        failure = transport_failure()
        runner, store = build_runner(
            [planner_response(), failure],
            run_id="trace-reasoner-failure",
        )

        with self.assertRaises(AgentCoreExecutionError) as raised:
            await run(runner)

        self.assertIs(raised.exception.__cause__, failure)
        trace = store.get("trace-reasoner-failure")
        self.assertIsNotNone(trace)
        assert trace is not None
        self.assertEqual(trace.status, "failed")
        self.assertEqual(
            [(node.node_name, node.status) for node in trace.nodes],
            [
                ("planner", "success"),
                ("skill_selection", "success"),
                ("skill_execution", "success"),
                ("legal_reasoner", "failed"),
            ],
        )
        self.assertEqual(trace.nodes[-1].error_category, "LLM_ERROR")

    async def test_verifier_failure_is_traced(self) -> None:
        failure = transport_failure()
        runner, store = build_runner(
            [planner_response(), reasoner_response(), failure],
            run_id="trace-verifier-failure",
        )

        with self.assertRaises(AgentCoreExecutionError) as raised:
            await run(runner)

        self.assertIs(raised.exception.__cause__, failure)
        trace = store.get("trace-verifier-failure")
        self.assertIsNotNone(trace)
        assert trace is not None
        self.assertEqual(trace.status, "failed")
        self.assertEqual(
            [(node.node_name, node.status) for node in trace.nodes],
            [
                ("planner", "success"),
                ("skill_selection", "success"),
                ("skill_execution", "success"),
                ("legal_reasoner", "success"),
                ("verifier", "failed"),
            ],
        )
        self.assertEqual(trace.nodes[-1].error_category, "LLM_ERROR")

    async def test_trace_logging_excludes_sensitive_content(self) -> None:
        failure = transport_failure()
        runner, _ = build_runner(
            [planner_response(), failure],
            run_id="trace-safe-log",
        )

        with self.assertLogs(
            "app.agent_core.execution_trace",
            level="INFO",
        ) as captured:
            with self.assertRaises(AgentCoreExecutionError):
                await run(runner)

        output = " ".join(captured.output)
        self.assertIn("AGENT_TRACE", output)
        self.assertIn("error_category=LLM_ERROR", output)
        self.assertNotIn(SENSITIVE_QUESTION, output)
        self.assertNotIn(SENSITIVE_DOCUMENT, output)
        self.assertNotIn(SENSITIVE_QUOTE, output)
        self.assertNotIn(SENSITIVE_EXCEPTION, output)
        self.assertNotIn("api.deepseek.com", output)


class ExecutionTraceSchemaTest(unittest.TestCase):
    def test_trace_model_contains_no_sensitive_payload_fields(self) -> None:
        store = AgentExecutionTraceStore()
        store.start_run("trace-model")
        store.start_node("trace-model", "planner")
        store.complete_node("trace-model", "planner")
        store.finish_run("trace-model", status="success")

        trace = store.get("trace-model")
        self.assertIsNotNone(trace)
        assert trace is not None
        self.assertEqual(
            set(trace.__dataclass_fields__),
            {
                "run_id",
                "start_time",
                "end_time",
                "duration_ms",
                "status",
                "nodes",
                "metrics",
            },
        )
        self.assertEqual(
            set(trace.nodes[0].__dataclass_fields__),
            {
                "node_name",
                "status",
                "start_time",
                "end_time",
                "duration_ms",
                "error_category",
            },
        )

    def test_public_agent_response_schema_is_unchanged(self) -> None:
        self.assertEqual(
            set(AgentSkillChatResponse.model_fields),
            {"skill", "analysis", "sources"},
        )


if __name__ == "__main__":
    unittest.main()
