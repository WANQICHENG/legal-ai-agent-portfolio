from __future__ import annotations

import json
import unittest
from typing import Any

from app.agent_core.graph import build_agent_core_graph
from app.agent_core.nodes.evidence_collector import EvidenceCollector
from app.agent_core.nodes.legal_reasoner import LegalReasoner
from app.agent_core.nodes.planner import Planner
from app.agent_core.nodes.verifier import SemanticVerifier
from app.agent_core.profiles import COMMERCIAL_LEGAL_REVIEW_PROFILE
from app.agent_core.schemas import AgentRuntimeContext, ToolExecutionResult
from app.agent_core.state import create_agent_state
from app.agent_core.tools.registry import ToolRegistry
from app.schemas.evidence import ContractEvidence


class SequenceLLM:
    def __init__(self, responses: list[dict[str, object]]) -> None:
        self.responses = list(responses)
        self.messages: list[str] = []

    async def chat_json(
        self, message: str, *, max_tokens: int = 4096, timeout_seconds: float = 60.0
    ) -> str:
        self.messages.append(message)
        return json.dumps(self.responses.pop(0), ensure_ascii=False)


class QueryRegistry(ToolRegistry):
    def __init__(self, results: dict[str, list[ContractEvidence]]) -> None:
        super().__init__()
        self.results = results
        self.calls: list[dict[str, Any]] = []

    async def execute(self, **kwargs: Any) -> ToolExecutionResult:
        self.calls.append(kwargs)
        query = kwargs["arguments"]["query"]
        evidence = self.results.get(query, [])
        return ToolExecutionResult(
            tool_name="contract_evidence_search",
            success=True,
            data={"evidence": [item.model_dump() for item in evidence]},
            result_count=len(evidence),
        )


def evidence(chunk_index: int, quote: str) -> ContractEvidence:
    return ContractEvidence(
        document_id="doc-A",
        filename="contract.pdf",
        page=chunk_index + 1,
        chunk_index=chunk_index,
        quote=quote,
    )


def planner_response() -> dict[str, object]:
    return {
        "intent": "contract_review",
        "party_role": None,
        "jurisdiction": "中国",
        "review_scope": ["liability"],
        "assumptions": [],
        "missing_context": [],
        "steps": [
            {
                "tool": "contract_evidence_search",
                "purpose": "检索合同风险条款",
                "query": "初始检索",
                "top_k": 5,
            }
        ],
    }


def candidate_response(
    *,
    risk: str = "付款期限较长",
    evidence_ids: list[str] | None = None,
) -> dict[str, object]:
    return {
        "issues": [
            {
                "clause": "合同条款",
                "risk": risk,
                "severity": "medium",
                "evidence_ids": evidence_ids or ["E1"],
                "suggestion": "建议协商修改",
                "risk_category": "PAYMENT_RISK",
            }
        ]
    }


def verifier_response(
    status: str,
    *,
    supported_ids: list[str] | None = None,
    retry_queries: list[str] | None = None,
) -> dict[str, object]:
    return {
        "candidate_id": "R1",
        "status": status,
        "supported_evidence_ids": (
            supported_ids
            if supported_ids is not None
            else (["E1"] if status == "supported" else [])
        ),
        "reason_code": f"semantic_{status}",
        "retry_queries": retry_queries or [],
    }


def initial_state(
    *,
    max_retries: int = 1,
    max_tool_calls: int = 8,
):
    return create_agent_state(
        runtime=AgentRuntimeContext(
            run_id="graph-run",
            user_id=1,
            document_id="doc-A",
            skill="commercial-legal.review",
            max_retries=max_retries,
            max_tool_calls=max_tool_calls,
        ),
        question="分析这份合同风险",
        skill_profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
    )


def graph_with(
    *,
    registry: QueryRegistry,
    reasoner_llm: SequenceLLM,
    verifier_llm: SequenceLLM,
):
    return build_agent_core_graph(
        planner=Planner(SequenceLLM([planner_response()])),
        evidence_collector=EvidenceCollector(registry),
        legal_reasoner=LegalReasoner(reasoner_llm),
        verifier=SemanticVerifier(verifier_llm),
    )


class AgentCoreGraphTest(unittest.IsolatedAsyncioTestCase):
    async def test_normal_graph_path_finishes_without_retry(self) -> None:
        registry = QueryRegistry({"初始检索": [evidence(0, "付款期限为九十日。")]})
        reasoner_llm = SequenceLLM([candidate_response()])
        verifier_llm = SequenceLLM([verifier_response("supported")])

        result = await graph_with(
            registry=registry,
            reasoner_llm=reasoner_llm,
            verifier_llm=verifier_llm,
        ).ainvoke(initial_state())

        self.assertEqual(
            [trace.node for trace in result["node_trace"]],
            ["planner", "evidence_collector", "legal_reasoner", "verifier"],
        )
        self.assertEqual(result["retry_count"], 0)
        self.assertEqual(result["verified_issue_ids"], ["R1"])
        self.assertEqual(len(result["final_result"].issues), 1)

    async def test_retry_graph_collects_new_evidence_and_reasons_again(self) -> None:
        registry = QueryRegistry(
            {
                "初始检索": [evidence(0, "乙方应赔偿对方因此遭受的损失。")],
                "责任上限 累计赔偿": [
                    evidence(1, "累计赔偿责任不超过合同总金额的百分之十。")
                ],
            }
        )
        reasoner_llm = SequenceLLM(
            [
                candidate_response(risk="责任上限可能不明确", evidence_ids=["E1"]),
                candidate_response(risk="合同设置了责任上限", evidence_ids=["E1", "E2"]),
            ]
        )
        verifier_llm = SequenceLLM(
            [
                verifier_response(
                    "needs_more_evidence",
                    retry_queries=["责任上限 累计赔偿"],
                ),
                verifier_response("supported", supported_ids=["E2"]),
            ]
        )

        result = await graph_with(
            registry=registry,
            reasoner_llm=reasoner_llm,
            verifier_llm=verifier_llm,
        ).ainvoke(initial_state())

        self.assertEqual(
            [trace.node for trace in result["node_trace"]],
            [
                "planner",
                "evidence_collector",
                "legal_reasoner",
                "verifier",
                "evidence_collector",
                "legal_reasoner",
                "verifier",
            ],
        )
        self.assertEqual(result["retry_count"], 1)
        self.assertEqual(result["tool_call_count"], 2)
        self.assertEqual([entry.evidence_id for entry in result["evidence_pool"]], ["E1", "E2"])
        self.assertIn("E1", reasoner_llm.messages[1])
        self.assertIn("E2", reasoner_llm.messages[1])
        self.assertEqual(result["final_result"].issues[0].evidence_ids, ["E2"])

    async def test_retry_limit_prevents_third_collector_round(self) -> None:
        registry = QueryRegistry(
            {
                "初始检索": [evidence(0, "赔偿损失。")],
                "责任上限": [evidence(1, "未发现明确上限。")],
            }
        )
        reasoner_llm = SequenceLLM([candidate_response(), candidate_response(evidence_ids=["E1", "E2"])])
        verifier_llm = SequenceLLM(
            [
                verifier_response("needs_more_evidence", retry_queries=["责任上限"]),
                verifier_response("needs_more_evidence", retry_queries=["更多责任条款"]),
            ]
        )

        result = await graph_with(
            registry=registry,
            reasoner_llm=reasoner_llm,
            verifier_llm=verifier_llm,
        ).ainvoke(initial_state(max_retries=1))

        self.assertEqual(result["retry_count"], 1)
        self.assertEqual(len(registry.calls), 2)
        self.assertEqual(
            [trace.node for trace in result["node_trace"]].count("evidence_collector"),
            2,
        )
        self.assertEqual(result["final_result"].issues, [])

    async def test_empty_evidence_graph_never_calls_reasoner_or_verifier_llm(self) -> None:
        registry = QueryRegistry({"初始检索": []})
        reasoner_llm = SequenceLLM([candidate_response()])
        verifier_llm = SequenceLLM([verifier_response("supported")])

        result = await graph_with(
            registry=registry,
            reasoner_llm=reasoner_llm,
            verifier_llm=verifier_llm,
        ).ainvoke(initial_state())

        self.assertEqual(reasoner_llm.messages, [])
        self.assertEqual(verifier_llm.messages, [])
        self.assertEqual(result["candidate_issues"], [])
        self.assertEqual(result["final_result"].issues, [])

    async def test_hallucinated_five_hundred_million_penalty_is_rejected(self) -> None:
        registry = QueryRegistry({"初始检索": [evidence(0, "付款期限为九十日。")]})
        reasoner_llm = SequenceLLM(
            [candidate_response(risk="合同约定甲方必须支付五亿元违约金")]
        )
        verifier_llm = SequenceLLM([verifier_response("unsupported")])

        result = await graph_with(
            registry=registry,
            reasoner_llm=reasoner_llm,
            verifier_llm=verifier_llm,
        ).ainvoke(initial_state())

        self.assertEqual(result["final_result"].issues, [])
        self.assertNotIn("五亿元", result["final_result"].summary)

    async def test_global_tool_budget_stops_additional_retry(self) -> None:
        registry = QueryRegistry(
            {
                "初始检索": [evidence(0, "赔偿损失。")],
                "责任上限": [evidence(1, "责任上限为百分之十。")],
            }
        )
        reasoner_llm = SequenceLLM([candidate_response(), candidate_response(evidence_ids=["E1", "E2"])])
        verifier_llm = SequenceLLM(
            [
                verifier_response("needs_more_evidence", retry_queries=["责任上限"]),
                verifier_response("needs_more_evidence", retry_queries=["间接损失"]),
            ]
        )

        result = await graph_with(
            registry=registry,
            reasoner_llm=reasoner_llm,
            verifier_llm=verifier_llm,
        ).ainvoke(initial_state(max_retries=2, max_tool_calls=2))

        self.assertEqual(result["tool_call_count"], 2)
        self.assertEqual(len(registry.calls), 2)
        self.assertEqual(result["retry_count"], 1)


if __name__ == "__main__":
    unittest.main()
