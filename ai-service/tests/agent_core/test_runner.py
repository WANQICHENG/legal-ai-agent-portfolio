from __future__ import annotations

import json
import unittest
from typing import Any

from app.agent_core.errors import AgentCoreExecutionError
from app.agent_core.runner import (
    AGENT_CORE_MAX_EVIDENCE,
    AGENT_CORE_MAX_RETRIES,
    AGENT_CORE_MAX_TOOL_CALLS,
    AgentCoreRunner,
)
from app.agent_core.schemas import AgentRunMode, VerifiedAgentResult
from app.agent_core.tools.contract_metadata import ContractMetadata
from app.schemas.evidence import ContractEvidence


class CapturingGraph:
    def __init__(self) -> None:
        self.states: list[dict[str, Any]] = []

    async def ainvoke(self, input: dict[str, Any]) -> dict[str, Any]:
        self.states.append(input)
        return {
            **input,
            "final_result": VerifiedAgentResult(
                summary="识别到 0 项经证据验证的合同风险。",
                issues=[],
            ),
        }


class SequenceLLM:
    def __init__(self, responses: list[dict[str, object]]) -> None:
        self.responses = list(responses)
        self.messages: list[str] = []

    async def chat_json(
        self, message: str, *, max_tokens: int = 4096, timeout_seconds: float = 60.0
    ) -> str:
        self.messages.append(message)
        return json.dumps(self.responses.pop(0), ensure_ascii=False)


class FakeRetriever:
    def __init__(self, result: list[ContractEvidence]) -> None:
        self.result = result
        self.calls: list[dict[str, Any]] = []

    def search_evidence(self, **kwargs: Any) -> list[ContractEvidence]:
        self.calls.append(kwargs)
        return self.result


class FakeMetadataProvider:
    def __init__(self) -> None:
        self.calls: list[dict[str, str]] = []

    def get_metadata(self, *, user_id: str, document_id: str) -> ContractMetadata:
        self.calls.append({"user_id": user_id, "document_id": document_id})
        return ContractMetadata(
            document_id=document_id,
            filename="contract.pdf",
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


class AgentCoreRunnerTest(unittest.IsolatedAsyncioTestCase):
    async def test_runner_constructs_fixed_trusted_batch_runtime(self) -> None:
        graph = CapturingGraph()
        runner = AgentCoreRunner(graph, run_id_factory=lambda: "system-run-id")

        result = await runner.run(
            user_id="17",
            document_id="doc-A",
            question="分析这份合同风险",
        )

        runtime = graph.states[0]["runtime"]
        self.assertEqual(runtime.run_id, "system-run-id")
        self.assertEqual(runtime.user_id, 17)
        self.assertEqual(runtime.document_id, "doc-A")
        self.assertEqual(runtime.skill, "commercial-legal.review")
        self.assertEqual(runtime.mode, AgentRunMode.BATCH_REVIEW)
        self.assertEqual(runtime.max_retries, AGENT_CORE_MAX_RETRIES)
        self.assertEqual(runtime.max_tool_calls, AGENT_CORE_MAX_TOOL_CALLS)
        self.assertEqual(runtime.max_evidence, AGENT_CORE_MAX_EVIDENCE)
        self.assertEqual(result.issues, [])

    async def test_external_input_cannot_supply_runtime_limits(self) -> None:
        graph = CapturingGraph()
        runner = AgentCoreRunner(graph)

        with self.assertRaises(TypeError):
            await runner.run(
                user_id=1,
                document_id="doc-A",
                question="审查合同",
                max_tool_calls=999,  # type: ignore[call-arg]
            )
        self.assertEqual(graph.states, [])

    async def test_non_numeric_authenticated_user_fails_before_graph(self) -> None:
        graph = CapturingGraph()
        runner = AgentCoreRunner(graph)

        with self.assertRaisesRegex(AgentCoreExecutionError, "numeric"):
            await runner.run(
                user_id="user-a",
                document_id="doc-A",
                question="审查合同",
            )
        self.assertEqual(graph.states, [])

    async def test_real_tool_wiring_forces_runner_user_and_document_scope(self) -> None:
        retriever = FakeRetriever(
            [
                ContractEvidence(
                    document_id="doc-A",
                    filename="contract.pdf",
                    page=2,
                    chunk_index=1,
                    quote="付款期限为九十日。",
                )
            ]
        )
        llm = SequenceLLM(
            [planner_response(), reasoner_response(), verifier_response()]
        )
        runner = AgentCoreRunner.from_services(
            retriever=retriever,  # type: ignore[arg-type]
            llm_service=llm,  # type: ignore[arg-type]
            metadata_provider=FakeMetadataProvider(),
            run_id_factory=lambda: "scope-run",
        )

        result = await runner.run(
            user_id=1,
            document_id="doc-A",
            question="审查付款风险",
        )

        self.assertEqual(
            retriever.calls,
            [
                {
                    "query": "付款期限",
                    "user_id": "1",
                    "limit": 5,
                    "document_id": "doc-A",
                }
            ],
        )
        self.assertEqual(result.issues[0].evidence[0].document_id, "doc-A")
        self.assertEqual(len(llm.messages), 3)

    async def test_empty_retrieval_skips_reasoner_and_verifier(self) -> None:
        retriever = FakeRetriever([])
        llm = SequenceLLM([planner_response()])
        runner = AgentCoreRunner.from_services(
            retriever=retriever,  # type: ignore[arg-type]
            llm_service=llm,  # type: ignore[arg-type]
            metadata_provider=FakeMetadataProvider(),
        )

        result = await runner.run(
            user_id=1,
            document_id="missing-doc",
            question="审查合同风险",
        )

        self.assertEqual(result.issues, [])
        self.assertEqual(len(llm.messages), 1)


if __name__ == "__main__":
    unittest.main()
