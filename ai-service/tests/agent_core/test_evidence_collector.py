from __future__ import annotations

import unittest
from typing import Any

from app.agent_core.nodes.evidence_collector import EvidenceCollector
from app.agent_core.profiles import COMMERCIAL_LEGAL_REVIEW_PROFILE
from app.agent_core.schemas import (
    AgentPlan,
    AgentRuntimeContext,
    ToolExecutionResult,
)
from app.agent_core.state import AgentState, create_agent_state
from app.agent_core.tools.registry import ToolRegistry
from app.schemas.evidence import ContractEvidence


def evidence(
    chunk_index: int,
    quote: str,
    *,
    document_id: str = "doc-A",
) -> ContractEvidence:
    return ContractEvidence(
        document_id=document_id,
        filename="contract.pdf",
        page=chunk_index + 1,
        chunk_index=chunk_index,
        quote=quote,
    )


def plan() -> AgentPlan:
    return AgentPlan.model_validate(
        {
            "intent": "contract_review",
            "party_role": None,
            "jurisdiction": "中国",
            "review_scope": ["payment", "liability"],
            "assumptions": ["中立审查"],
            "missing_context": ["party_role"],
            "steps": [
                {"tool": "contract_metadata", "purpose": "读取元数据"},
                {
                    "tool": "contract_evidence_search",
                    "purpose": "检索付款条款",
                    "query": "付款期限",
                    "top_k": 3,
                },
            ],
        }
    )


def make_state(
    *,
    max_tool_calls: int = 8,
    max_evidence: int = 20,
) -> AgentState:
    state = create_agent_state(
        runtime=AgentRuntimeContext(
            run_id="collector-run",
            user_id=1,
            document_id="doc-A",
            skill="commercial-legal.review",
            max_tool_calls=max_tool_calls,
            max_evidence=max_evidence,
        ),
        question="分析合同风险",
        skill_profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
    )
    state["plan"] = plan()
    return state


class FakeRegistry(ToolRegistry):
    def __init__(self, search_results: list[list[ContractEvidence]]) -> None:
        super().__init__()
        self.search_results = list(search_results)
        self.calls: list[dict[str, Any]] = []

    async def execute(self, **kwargs: Any) -> ToolExecutionResult:
        self.calls.append(kwargs)
        name = kwargs["name"]
        if name == "contract_metadata":
            return ToolExecutionResult(
                tool_name=name,
                success=True,
                data={"metadata": {"document_id": "doc-A"}},
                result_count=1,
            )
        result = self.search_results.pop(0)
        return ToolExecutionResult(
            tool_name=name,
            success=True,
            data={"evidence": [item.model_dump() for item in result]},
            result_count=len(result),
        )


def apply_update(state: AgentState, update: dict[str, Any]) -> AgentState:
    state.update(update)  # type: ignore[typeddict-item]
    return state


class EvidenceCollectorTest(unittest.IsolatedAsyncioTestCase):
    async def test_plan_steps_use_registry_and_assign_stable_evidence_ids(self) -> None:
        registry = FakeRegistry(
            [[evidence(0, "九十日内付款"), evidence(1, "赔偿直接损失")]]
        )
        state = make_state()

        update = await EvidenceCollector(registry).collect(state)

        self.assertEqual([call["name"] for call in registry.calls], [
            "contract_metadata",
            "contract_evidence_search",
        ])
        self.assertTrue(all(call["runtime"] is state["runtime"] for call in registry.calls))
        self.assertEqual(registry.calls[1]["arguments"], {"query": "付款期限", "top_k": 3})
        self.assertEqual(
            [entry.evidence_id for entry in update["evidence_pool"]],
            ["E1", "E2"],
        )
        self.assertEqual(update["next_evidence_seq"], 3)
        self.assertEqual(update["tool_call_count"], 2)
        self.assertEqual(len(update["tool_trace"]), 2)

    async def test_retry_only_runs_queries_and_keeps_duplicate_evidence_id(self) -> None:
        first = evidence(0, "九十日内付款")
        second = evidence(1, "责任上限为合同金额百分之十")
        registry = FakeRegistry([[first], [first, second]])
        collector = EvidenceCollector(registry)
        state = make_state()

        apply_update(state, await collector.collect(state))
        original_entry = state["evidence_pool"][0]
        state["retry_queries"] = ["责任上限", "责任上限", " "]
        apply_update(state, await collector.collect(state))

        self.assertEqual([call["name"] for call in registry.calls], [
            "contract_metadata",
            "contract_evidence_search",
            "contract_evidence_search",
        ])
        self.assertEqual(registry.calls[-1]["arguments"]["query"], "责任上限")
        self.assertEqual([entry.evidence_id for entry in state["evidence_pool"]], ["E1", "E2"])
        self.assertIs(state["evidence_pool"][0], original_entry)
        self.assertEqual(state["next_evidence_seq"], 3)
        self.assertEqual(state["retry_count"], 1)
        self.assertEqual(state["retry_queries"], [])

    async def test_evidence_budget_stops_at_first_two_unique_items(self) -> None:
        registry = FakeRegistry(
            [[evidence(index, f"条款 {index}") for index in range(5)]]
        )
        state = make_state(max_evidence=2)

        update = await EvidenceCollector(registry).collect(state)

        self.assertEqual(len(update["evidence_pool"]), 2)
        self.assertEqual([entry.evidence_id for entry in update["evidence_pool"]], ["E1", "E2"])
        self.assertEqual(update["next_evidence_seq"], 3)

    async def test_retry_shares_global_tool_budget(self) -> None:
        registry = FakeRegistry(
            [
                [evidence(0, "初始证据")],
                [evidence(1, "第一次补证")],
            ]
        )
        state = make_state(max_tool_calls=2)
        state["plan"] = state["plan"].model_copy(update={"steps": state["plan"].steps[1:]})
        collector = EvidenceCollector(registry)

        apply_update(state, await collector.collect(state))
        state["retry_queries"] = ["责任上限", "间接损失"]
        apply_update(state, await collector.collect(state))

        self.assertEqual(state["tool_call_count"], 2)
        self.assertEqual(len(registry.calls), 2)
        self.assertEqual(registry.calls[-1]["tool_calls_used"], 1)
        self.assertEqual(registry.calls[-1]["runtime"].document_id, "doc-A")
        self.assertNotIn("user_id", registry.calls[-1]["arguments"])
        self.assertNotIn("document_id", registry.calls[-1]["arguments"])


if __name__ == "__main__":
    unittest.main()
