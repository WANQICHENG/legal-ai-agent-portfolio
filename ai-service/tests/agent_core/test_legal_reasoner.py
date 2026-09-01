from __future__ import annotations

import json
import unittest

from app.agent_core.errors import AgentReasoningError
from app.agent_core.nodes.legal_reasoner import LegalReasoner
from app.agent_core.profiles import COMMERCIAL_LEGAL_REVIEW_PROFILE
from app.agent_core.schemas import (
    AgentPlan,
    AgentRuntimeContext,
    CandidateRiskIssue,
    EvidenceEntry,
    ModelCandidateRiskIssue,
)
from app.agent_core.state import AgentState, create_agent_state
from app.schemas.evidence import ContractEvidence


class FakeLLM:
    def __init__(self, response: dict[str, object] | str) -> None:
        self.response = response
        self.messages: list[str] = []
        self.max_tokens_seen: list[int] = []
        self.timeout_seconds_seen: list[float] = []
        self.thinking_modes_seen: list[str | None] = []

    async def chat_json(
        self,
        message: str,
        *,
        max_tokens: int = 4096,
        timeout_seconds: float = 60.0,
        thinking_mode: str | None = None,
    ) -> str:
        self.messages.append(message)
        self.max_tokens_seen.append(max_tokens)
        self.timeout_seconds_seen.append(timeout_seconds)
        self.thinking_modes_seen.append(thinking_mode)
        if isinstance(self.response, str):
            return self.response
        return json.dumps(self.response, ensure_ascii=False)


def make_state(*, with_evidence: bool = True) -> AgentState:
    state = create_agent_state(
        runtime=AgentRuntimeContext(
            run_id="reasoner-run",
            user_id=1,
            document_id="doc-A",
            skill="commercial-legal.review",
        ),
        question="分析付款风险",
        skill_profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
    )
    state["plan"] = AgentPlan.model_validate(
        {
            "intent": "contract_review",
            "party_role": None,
            "jurisdiction": "中国",
            "review_scope": ["payment"],
            "assumptions": ["中立审查"],
            "missing_context": ["party_role"],
            "steps": [],
        }
    )
    if with_evidence:
        state["evidence_pool"] = [
            EvidenceEntry(
                evidence_id="E1",
                evidence=ContractEvidence(
                    document_id="doc-A",
                    filename="contract.pdf",
                    page=2,
                    chunk_index=1,
                    quote="甲方应当在收到发票后九十日内付款。",
                ),
            )
        ]
        state["next_evidence_seq"] = 2
    return state


def model_issue(*, evidence_ids: list[str] | None = None) -> dict[str, object]:
    return {
        "clause": "付款条款",
        "risk": "付款期限较长",
        "severity": "medium",
        "evidence_ids": evidence_ids if evidence_ids is not None else ["E1"],
        "suggestion": "协商缩短付款期限",
        "risk_category": "PAYMENT_RISK",
    }


class LegalReasonerTest(unittest.IsolatedAsyncioTestCase):
    def test_model_schema_requires_primary_risk_category(self) -> None:
        required = ModelCandidateRiskIssue.model_json_schema()["required"]

        self.assertIn("risk_category", required)

    async def test_numbered_evidence_is_injected_and_runtime_assigns_candidate_ids(self) -> None:
        llm = FakeLLM({"issues": [model_issue(), model_issue()]})

        update = await LegalReasoner(llm).reason(make_state())

        candidates = update["candidate_issues"]
        self.assertEqual([item.candidate_id for item in candidates], ["R1", "R2"])
        self.assertIn("E1", llm.messages[0])
        self.assertIn("[Page 2]", llm.messages[0])
        self.assertIn("甲方应当在收到发票后九十日内付款。", llm.messages[0])
        self.assertIn("只能依据", llm.messages[0])
        self.assertNotIn("doc-A", llm.messages[0])
        self.assertEqual(llm.max_tokens_seen, [8192])
        self.assertEqual(llm.timeout_seconds_seen, [90.0])
        self.assertEqual(llm.thinking_modes_seen, ["disabled"])

    async def test_empty_evidence_does_not_call_llm(self) -> None:
        llm = FakeLLM({"issues": [model_issue()]})

        update = await LegalReasoner(llm).reason(make_state(with_evidence=False))

        self.assertEqual(update["candidate_issues"], [])
        self.assertEqual(llm.messages, [])
        self.assertIn("empty_evidence_guard=true", update["node_trace"][-1].summary)

    async def test_unknown_evidence_id_is_preserved_for_deterministic_gate(self) -> None:
        llm = FakeLLM({"issues": [model_issue(evidence_ids=["E999"])]})

        update = await LegalReasoner(llm).reason(make_state())

        self.assertEqual(update["candidate_issues"][0].evidence_ids, ["E999"])

    async def test_llm_cannot_return_scope_or_candidate_id(self) -> None:
        injected = model_issue()
        injected.update(
            {
                "candidate_id": "R999",
                "document_id": "doc-B",
                "page": 99,
                "quote": "伪造原文",
            }
        )
        llm = FakeLLM({"issues": [injected]})

        with self.assertRaises(AgentReasoningError):
            await LegalReasoner(llm).reason(make_state())

        for forbidden in (
            "candidate_id",
            "user_id",
            "document_id",
            "page",
            "quote",
            "filename",
        ):
            self.assertNotIn(forbidden, ModelCandidateRiskIssue.model_fields)

    async def test_retry_analysis_replaces_old_candidate_set(self) -> None:
        state = make_state()
        state["candidate_issues"] = [
            CandidateRiskIssue(
                candidate_id="R1",
                clause="旧条款",
                risk="旧风险",
                severity="low",
                evidence_ids=["E1"],
                suggestion="旧建议",
            )
        ]
        llm = FakeLLM({"issues": [model_issue()]})

        update = await LegalReasoner(llm).reason(state)

        self.assertEqual(len(update["candidate_issues"]), 1)
        self.assertEqual(update["candidate_issues"][0].clause, "付款条款")
        self.assertNotEqual(update["candidate_issues"][0].risk, "旧风险")


if __name__ == "__main__":
    unittest.main()
