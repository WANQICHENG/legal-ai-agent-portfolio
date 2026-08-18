from __future__ import annotations

import json
import unittest

from app.agent_core.nodes.verifier import DeterministicEvidenceGate, SemanticVerifier
from app.agent_core.profiles import COMMERCIAL_LEGAL_REVIEW_PROFILE
from app.agent_core.schemas import (
    AgentRuntimeContext,
    CandidateRiskIssue,
    EvidenceEntry,
    VerificationStatus,
)
from app.agent_core.state import AgentState, create_agent_state
from app.schemas.evidence import ContractEvidence


class FakeLLM:
    def __init__(self, responses: list[dict[str, object]]) -> None:
        self.responses = list(responses)
        self.messages: list[str] = []

    async def chat_json(self, message: str) -> str:
        self.messages.append(message)
        return json.dumps(self.responses.pop(0), ensure_ascii=False)


def make_evidence(
    *,
    document_id: str = "doc-A",
    page: int | None = 2,
    chunk_index: int = 1,
    quote: str = "付款期限为九十日。",
    filename: str = "contract.pdf",
) -> EvidenceEntry:
    return EvidenceEntry(
        evidence_id="E1",
        evidence=ContractEvidence(
            document_id=document_id,
            filename=filename,
            page=page,
            chunk_index=chunk_index,
            quote=quote,
        ),
    )


def candidate(
    *,
    evidence_ids: list[str] | None = None,
    risk: str = "付款期限较长",
) -> CandidateRiskIssue:
    return CandidateRiskIssue(
        candidate_id="R1",
        clause="付款条款",
        risk=risk,
        severity="medium",
        evidence_ids=evidence_ids if evidence_ids is not None else ["E1"],
        suggestion="协商缩短付款期限",
    )


def state_with(
    *,
    issue: CandidateRiskIssue | None = None,
    entry: EvidenceEntry | None = None,
) -> AgentState:
    state = create_agent_state(
        runtime=AgentRuntimeContext(
            run_id="verify-run",
            user_id=1,
            document_id="doc-A",
            skill="commercial-legal.review",
        ),
        question="分析合同风险",
        skill_profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
    )
    state["evidence_pool"] = [entry or make_evidence()]
    state["candidate_issues"] = [issue or candidate()]
    return state


def decision(
    status: str,
    *,
    supported_evidence_ids: list[str] | None = None,
    retry_queries: list[str] | None = None,
) -> dict[str, object]:
    return {
        "candidate_id": "R1",
        "status": status,
        "supported_evidence_ids": (
            supported_evidence_ids
            if supported_evidence_ids is not None
            else (["E1"] if status == "supported" else [])
        ),
        "reason_code": f"semantic_{status}",
        "retry_queries": retry_queries or [],
    }


class DeterministicEvidenceGateTest(unittest.TestCase):
    def test_valid_candidate_passes_and_duplicate_ids_are_cleaned(self) -> None:
        state = state_with(issue=candidate(evidence_ids=["E1", "E1"]))

        result = DeterministicEvidenceGate().check(state["candidate_issues"][0], state)

        self.assertIsNone(result.rejection)
        self.assertEqual(result.candidate.evidence_ids, ["E1"])  # type: ignore[union-attr]

    def test_unknown_or_empty_evidence_ids_are_rejected(self) -> None:
        for ids, reason in (
            (["E999"], "candidate_evidence_id_not_found"),
            ([], "candidate_evidence_ids_empty"),
        ):
            with self.subTest(ids=ids):
                state = state_with(issue=candidate(evidence_ids=ids))
                result = DeterministicEvidenceGate().check(
                    state["candidate_issues"][0], state
                )
                self.assertIsNone(result.candidate)
                self.assertEqual(result.rejection.status, VerificationStatus.UNSUPPORTED)  # type: ignore[union-attr]
                self.assertEqual(result.rejection.reason_code, reason)  # type: ignore[union-attr]

    def test_wrong_document_and_invalid_metadata_are_rejected(self) -> None:
        cases = (
            (make_evidence(document_id="doc-B"), "evidence_wrong_document"),
            (make_evidence(quote=" "), "evidence_quote_empty"),
            (make_evidence(page=0), "evidence_page_invalid"),
            (make_evidence(chunk_index=-1), "evidence_chunk_index_invalid"),
            (make_evidence(filename=" "), "evidence_filename_empty"),
        )
        for entry, expected_reason in cases:
            with self.subTest(reason=expected_reason):
                state = state_with(entry=entry)
                result = DeterministicEvidenceGate().check(
                    state["candidate_issues"][0], state
                )
                self.assertEqual(result.rejection.reason_code, expected_reason)  # type: ignore[union-attr]

    def test_invalid_severity_is_rejected_defensively(self) -> None:
        invalid = CandidateRiskIssue.model_construct(
            candidate_id="R1",
            clause="付款",
            risk="风险",
            severity="extreme",
            evidence_ids=["E1"],
            suggestion="建议",
        )
        state = state_with(issue=invalid)

        result = DeterministicEvidenceGate().check(invalid, state)

        self.assertEqual(result.rejection.reason_code, "candidate_severity_invalid")  # type: ignore[union-attr]


class SemanticVerifierTest(unittest.IsolatedAsyncioTestCase):
    async def test_supported_issue_is_bound_to_trusted_evidence(self) -> None:
        llm = FakeLLM([decision("supported")])

        update = await SemanticVerifier(llm).verify(state_with())

        verification = update["verification"]
        self.assertEqual(verification.supported_count, 1)
        self.assertEqual(update["verified_issue_ids"], ["R1"])
        self.assertEqual(len(update["final_result"].issues), 1)
        bound = update["final_result"].issues[0].evidence[0]
        self.assertEqual(bound.document_id, "doc-A")
        self.assertEqual(bound.quote, "付款期限为九十日。")

    async def test_needs_more_evidence_produces_ordered_unique_queries(self) -> None:
        llm = FakeLLM(
            [
                decision(
                    "needs_more_evidence",
                    retry_queries=["责任上限", " ", "责任上限", "间接损失"],
                )
            ]
        )

        update = await SemanticVerifier(llm).verify(state_with())

        verification = update["verification"]
        self.assertTrue(verification.requires_more_evidence)
        self.assertEqual(verification.retry_queries, ["责任上限", "间接损失"])
        self.assertEqual(update["final_result"].issues, [])

    async def test_unsupported_hallucination_is_excluded_from_final_result(self) -> None:
        hallucination = candidate(risk="合同约定甲方必须支付五亿元违约金")
        llm = FakeLLM([decision("unsupported")])

        update = await SemanticVerifier(llm).verify(state_with(issue=hallucination))

        self.assertEqual(update["verification"].unsupported_count, 1)
        self.assertEqual(update["final_result"].issues, [])
        self.assertNotIn("五亿元", update["final_result"].summary)

    async def test_invalid_evidence_id_is_rejected_before_semantic_llm(self) -> None:
        llm = FakeLLM([decision("supported")])

        update = await SemanticVerifier(llm).verify(
            state_with(issue=candidate(evidence_ids=["E999"]))
        )

        self.assertEqual(llm.messages, [])
        self.assertEqual(update["verification"].unsupported_count, 1)
        self.assertEqual(update["final_result"].issues, [])

    async def test_semantic_verifier_cannot_expand_supported_evidence_scope(self) -> None:
        llm = FakeLLM(
            [decision("supported", supported_evidence_ids=["E1", "E999"])]
        )

        update = await SemanticVerifier(llm).verify(state_with())

        item = update["verification"].issues[0]
        self.assertEqual(item.status, VerificationStatus.UNSUPPORTED)
        self.assertEqual(item.reason_code, "semantic_evidence_outside_candidate")
        self.assertEqual(update["final_result"].issues, [])


if __name__ == "__main__":
    unittest.main()
