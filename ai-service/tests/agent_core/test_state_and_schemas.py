from __future__ import annotations

import unittest

from pydantic import ValidationError

from app.agent_core.profiles import COMMERCIAL_LEGAL_REVIEW_PROFILE
from app.agent_core.schemas import (
    AgentRunMode,
    AgentRuntimeContext,
    EvidenceEntry,
    EvidenceSearchStep,
    MetadataStep,
    ReviewDimension,
    evidence_id_for,
)
from app.agent_core.state import create_agent_state
from app.agent_core.tracing import NodeTrace, ToolTrace, elapsed_ms, trace_started
from app.schemas.evidence import ContractEvidence


def runtime() -> AgentRuntimeContext:
    return AgentRuntimeContext(
        run_id="run-1",
        user_id=1,
        document_id="doc-A",
        skill="commercial-legal.review",
    )


class AgentRuntimeContextTest(unittest.TestCase):
    def test_defaults_and_modes(self) -> None:
        context = runtime()

        self.assertEqual(context.mode, AgentRunMode.BATCH_REVIEW)
        self.assertEqual(context.max_retries, 1)
        self.assertEqual(context.max_tool_calls, 8)
        self.assertEqual(context.max_evidence, 20)
        self.assertEqual(
            AgentRuntimeContext(
                run_id="run-2",
                user_id=2,
                document_id="doc-B",
                skill="commercial-legal.review",
                mode="interactive",
            ).mode,
            AgentRunMode.INTERACTIVE,
        )

    def test_security_scope_and_limits_are_immutable(self) -> None:
        context = runtime()

        for field, value in (
            ("user_id", 999),
            ("document_id", "doc-B"),
            ("max_tool_calls", 999),
        ):
            with self.subTest(field=field), self.assertRaises(ValidationError):
                setattr(context, field, value)

    def test_runtime_rejects_invalid_limits_and_extra_fields(self) -> None:
        values = runtime().model_dump()
        values["max_tool_calls"] = 0
        with self.assertRaises(ValidationError):
            AgentRuntimeContext.model_validate(values)

        values = runtime().model_dump()
        values["tenant"] = "other"
        with self.assertRaises(ValidationError):
            AgentRuntimeContext.model_validate(values)


class AgentSchemaTest(unittest.TestCase):
    def test_evidence_search_step_is_strict_and_bounded(self) -> None:
        step = EvidenceSearchStep(
            tool="contract_evidence_search",
            purpose="检索付款条款",
            query="付款期限",
            top_k=5,
        )

        self.assertEqual(step.top_k, 5)
        for invalid_top_k in (0, 6):
            with self.subTest(top_k=invalid_top_k), self.assertRaises(ValidationError):
                EvidenceSearchStep(
                    tool="contract_evidence_search",
                    purpose="检索",
                    query="付款",
                    top_k=invalid_top_k,
                )
        with self.assertRaises(ValidationError):
            EvidenceSearchStep.model_validate(
                {
                    "tool": "contract_evidence_search",
                    "purpose": "检索",
                    "query": "付款",
                    "top_k": 2,
                    "user_id": 999,
                }
            )

    def test_metadata_step_rejects_scope_injection(self) -> None:
        with self.assertRaises(ValidationError):
            MetadataStep.model_validate(
                {
                    "tool": "contract_metadata",
                    "purpose": "读取元数据",
                    "document_id": "doc-B",
                }
            )

    def test_evidence_entry_reuses_public_contract_evidence(self) -> None:
        evidence = ContractEvidence(
            document_id="doc-A",
            filename="contract.pdf",
            page=2,
            chunk_index=3,
            quote="九十日内付款。",
        )
        entry = EvidenceEntry(evidence_id=evidence_id_for(1), evidence=evidence)

        self.assertIs(entry.evidence, evidence)
        self.assertEqual(entry.evidence_id, "E1")
        with self.assertRaises(ValueError):
            evidence_id_for(0)
        with self.assertRaises(ValidationError):
            EvidenceEntry(evidence_id="e1", evidence=evidence)


class AgentStateAndTraceTest(unittest.TestCase):
    def test_initial_state_is_minimal_and_deterministic(self) -> None:
        state = create_agent_state(
            runtime=runtime(),
            question="  分析这份合同风险  ",
            skill_profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
        )

        self.assertEqual(state["question"], "分析这份合同风险")
        self.assertIsNone(state["plan"])
        self.assertEqual(state["evidence_pool"], [])
        self.assertEqual(state["next_evidence_seq"], 1)
        self.assertEqual(state["retry_count"], 0)
        self.assertEqual(state["node_trace"], [])
        self.assertEqual(state["tool_trace"], [])

    def test_trace_models_only_store_execution_summary(self) -> None:
        started = trace_started()
        node = NodeTrace(
            node="planner",
            status="success",
            duration_ms=elapsed_ms(started),
            summary="generated two tool steps",
        )
        tool = ToolTrace(
            tool="contract_metadata",
            duration_ms=1.5,
            success=True,
            result_count=1,
        )

        self.assertGreaterEqual(node.duration_ms, 0)
        self.assertIsNone(tool.error_code)
        self.assertNotIn("prompt", NodeTrace.model_fields)
        self.assertNotIn("response", ToolTrace.model_fields)

    def test_review_dimension_values_match_phase_contract(self) -> None:
        self.assertEqual(
            {item.value for item in ReviewDimension},
            {
                "service_scope",
                "payment",
                "term",
                "renewal",
                "termination",
                "liability",
                "other",
            },
        )


if __name__ == "__main__":
    unittest.main()
