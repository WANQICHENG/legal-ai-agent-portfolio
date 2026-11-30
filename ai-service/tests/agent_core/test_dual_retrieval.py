from __future__ import annotations

import json
import unittest
from typing import Any

from app.agent_core.citation_builder import build_legal_citation
from app.agent_core.evidence_adapter import EvidenceMergeNode, merge_evidence
from app.agent_core.graph import build_agent_core_graph
from app.agent_core.nodes.legal_retrieval import LegalRetrievalNode
from app.agent_core.nodes.verifier import SemanticVerifier
from app.agent_core.profiles import COMMERCIAL_LEGAL_REVIEW_PROFILE
from app.agent_core.report_adapter import AgentReportAdapter
from app.agent_core.schemas import (
    AgentPlan,
    AgentRuntimeContext,
    CandidateRiskIssue,
    EvidenceEntry,
    IssueVerification,
    LegalEvidence,
    LegalEvidenceEntry,
    RiskEvidenceBinding,
    VerificationResult,
    VerifiedAgentResult,
    VerifiedRiskIssue,
)
from app.agent_core.state import AgentState, create_agent_state
from app.schemas.evidence import ContractEvidence
from legal_knowledge.retriever import LegalArticleResult


def contract_evidence() -> ContractEvidence:
    return ContractEvidence(
        document_id="doc-A",
        filename="contract.pdf",
        page=2,
        chunk_index=1,
        quote="甲方应在收到发票后九十日内付款。",
    )


def legal_result() -> LegalArticleResult:
    return LegalArticleResult(
        article_id="civil-code-509",
        law_name="中华人民共和国民法典",
        article_number="第五百零九条",
        content="当事人应当按照约定全面履行自己的义务。",
        score=0.92,
        metadata={
            "category": "contract",
            "status": "active",
            "effective_date": "2021-01-01",
            "source": "sample-source",
        },
    )


def legal_evidence() -> LegalEvidence:
    result = legal_result()
    return LegalEvidence(
        article_id=result.article_id,
        law_name=result.law_name,
        article_number=result.article_number,
        content=result.content,
        score=result.score,
        category=result.metadata["category"],
        status="active",
        effective_date=result.metadata["effective_date"],
        source=result.metadata["source"],
    )


def state_with_plan() -> AgentState:
    state = create_agent_state(
        runtime=AgentRuntimeContext(
            run_id="dual-run",
            user_id=1,
            document_id="doc-A",
            skill="commercial-legal.review",
        ),
        question="请分析付款期限风险",
        skill_profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
    )
    state["plan"] = AgentPlan(
        intent="contract_review",
        party_role=None,
        jurisdiction="中国",
        review_scope=["payment"],
        assumptions=[],
        missing_context=[],
        steps=[],
    )
    state["evidence_pool"] = [
        EvidenceEntry(evidence_id="E1", evidence=contract_evidence())
    ]
    state["contract_evidence"] = list(state["evidence_pool"])
    return state


class RecordingLegalRetriever:
    def __init__(self, results: list[LegalArticleResult]) -> None:
        self.results = results
        self.calls: list[dict[str, Any]] = []

    def search(
        self,
        query: str,
        top_k: int = 5,
        *,
        category: str | None = None,
        status: str | None = None,
    ) -> list[LegalArticleResult]:
        self.calls.append(
            {
                "query": query,
                "top_k": top_k,
                "category": category,
                "status": status,
            }
        )
        return self.results


class FailingLegalRetriever:
    def search(
        self,
        query: str,
        top_k: int = 5,
        *,
        category: str | None = None,
        status: str | None = None,
    ) -> list[LegalArticleResult]:
        raise RuntimeError("sensitive legal retriever failure")


class RecordingVerifierLLM:
    def __init__(self, response: dict[str, object]) -> None:
        self.response = response
        self.messages: list[str] = []

    async def chat_json(
        self, message: str, *, max_tokens: int = 4096, timeout_seconds: float = 60.0
    ) -> str:
        self.messages.append(message)
        return json.dumps(self.response, ensure_ascii=False)


class StubPlanner:
    async def plan(self, **_: Any) -> AgentPlan:
        return AgentPlan(
            intent="contract_review",
            party_role=None,
            jurisdiction="中国",
            review_scope=["payment"],
            assumptions=[],
            missing_context=[],
            steps=[],
        )


class StubCollector:
    async def collect(self, state: AgentState) -> dict[str, Any]:
        pool = [EvidenceEntry(evidence_id="E1", evidence=contract_evidence())]
        return {
            "evidence_pool": pool,
            "contract_evidence": pool,
        }


class CapturingReasoner:
    def __init__(self) -> None:
        self.seen_state: AgentState | None = None

    async def reason(self, state: AgentState) -> dict[str, Any]:
        self.seen_state = state
        return {"candidate_issues": []}


class StubVerifier:
    async def verify(self, state: AgentState) -> dict[str, Any]:
        return {
            "verification": VerificationResult(
                issues=[],
                requires_more_evidence=False,
                retry_queries=[],
                supported_count=0,
                unsupported_count=0,
                needs_more_evidence_count=0,
            ),
            "retry_queries": [],
            "verified_issue_ids": [],
            "final_result": VerifiedAgentResult(summary="无风险", issues=[]),
        }


class DualRetrievalTest(unittest.IsolatedAsyncioTestCase):
    def test_state_has_separate_empty_legal_evidence(self) -> None:
        state = state_with_plan()

        self.assertEqual(state["legal_evidence"], [])
        self.assertEqual(state["merged_evidence"], [])
        self.assertFalse(state["legal_retrieval_attempted"])
        self.assertEqual(state["contract_evidence"][0].evidence.document_id, "doc-A")

    async def test_legal_retrieval_uses_active_contract_filter(self) -> None:
        retriever = RecordingLegalRetriever([legal_result()])
        result = await LegalRetrievalNode(retriever, top_k=3).retrieve(
            state_with_plan()
        )

        self.assertEqual(
            retriever.calls,
            [
                {
                    "query": "请分析付款期限风险 payment",
                    "top_k": 3,
                    "category": "contract",
                    "status": "active",
                }
            ],
        )
        self.assertEqual(result["legal_evidence"][0].evidence_id, "L1")
        self.assertEqual(
            result["legal_evidence"][0].evidence.article_number,
            "第五百零九条",
        )
        self.assertTrue(result["legal_retrieval_attempted"])

    async def test_legal_retrieval_failure_degrades_to_empty_legal_evidence(
        self,
    ) -> None:
        state = state_with_plan()
        original_contract_evidence = list(state["evidence_pool"])

        with self.assertLogs(
            "app.agent_core.nodes.legal_retrieval",
            level="WARNING",
        ) as logs:
            result = await LegalRetrievalNode(FailingLegalRetriever()).retrieve(state)

        self.assertEqual(result["legal_evidence"], [])
        self.assertTrue(result["legal_retrieval_attempted"])
        self.assertEqual(state["evidence_pool"], original_contract_evidence)
        self.assertNotIn("sensitive legal retriever failure", "\n".join(logs.output))

    async def test_graph_connects_legal_retrieval_and_merge_without_altering_contract(
        self,
    ) -> None:
        retriever = RecordingLegalRetriever([legal_result()])
        reasoner = CapturingReasoner()
        graph = build_agent_core_graph(
            planner=StubPlanner(),
            evidence_collector=StubCollector(),
            legal_retrieval=LegalRetrievalNode(retriever),
            evidence_merger=EvidenceMergeNode(),
            legal_reasoner=reasoner,
            verifier=StubVerifier(),
        )

        result = await graph.ainvoke(
            create_agent_state(
                runtime=AgentRuntimeContext(
                    run_id="graph-dual",
                    user_id=1,
                    document_id="doc-A",
                    skill="commercial-legal.review",
                ),
                question="请分析付款风险",
                skill_profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
            )
        )

        self.assertIsNotNone(reasoner.seen_state)
        assert reasoner.seen_state is not None
        self.assertEqual(
            reasoner.seen_state["contract_evidence"][0].evidence,
            contract_evidence(),
        )
        self.assertEqual(
            [item.type for item in reasoner.seen_state["merged_evidence"]],
            ["contract", "legal"],
        )
        self.assertEqual(result["evidence_pool"][0].evidence.document_id, "doc-A")

    async def test_merge_adapter_keeps_contract_and_legal_types_distinct(self) -> None:
        state = state_with_plan()
        legal_entry = LegalEvidenceEntry(
            evidence_id="L1",
            evidence=legal_evidence(),
        )

        merged = merge_evidence(state["evidence_pool"], [legal_entry])

        self.assertEqual(merged[0].type, "contract")
        self.assertEqual(merged[1].type, "legal")
        self.assertEqual(merged[0].quote, contract_evidence().quote)
        self.assertEqual(merged[1].article_number, "第五百零九条")

    async def test_report_adapter_adds_legal_citation_without_changing_issue_schema(
        self,
    ) -> None:
        result = VerifiedAgentResult(
            summary="识别到一项风险。",
            issues=[
                VerifiedRiskIssue(
                    candidate_id="R1",
                    clause="付款条款",
                    risk="付款期限较长。",
                    severity="medium",
                    evidence_ids=["E1"],
                    evidence=[contract_evidence()],
                    legal_evidence=[legal_evidence()],
                    legal_citations=[
                        build_legal_citation(
                            LegalEvidenceEntry(
                                evidence_id="L1",
                                evidence=legal_evidence(),
                            )
                        )
                    ],
                    evidence_binding=RiskEvidenceBinding(
                        contract_citations=["E1"],
                        legal_citations=["L1"],
                    ),
                    suggestion="建议缩短付款期限。",
                )
            ],
        )

        report = AgentReportAdapter().from_verified(
            result,
            expected_document_id="doc-A",
        )

        self.assertEqual(report.issues[0].evidence, [contract_evidence()])
        self.assertEqual(report.sources[0]["document_id"], "doc-A")
        self.assertEqual(report.sources[1]["type"], "legal")
        self.assertEqual(
            report.sources[1]["article_number"],
            "第五百零九条",
        )
        self.assertNotIn("content", report.sources[1])
        self.assertNotIn("legal_evidence", report.issues[0].model_dump())

    async def test_legal_claim_without_legal_evidence_is_not_verified(
        self,
    ) -> None:
        state = state_with_plan()
        state["candidate_issues"] = [
            CandidateRiskIssue(
                candidate_id="R1",
                clause="付款条款",
                risk="依据民法典，该付款条款违反法律规定。",
                severity="high",
                evidence_ids=["E1"],
                legal_evidence_ids=[],
                requires_legal_evidence=True,
                suggestion="建议依法修改。",
            )
        ]
        llm = RecordingVerifierLLM({})

        update = await SemanticVerifier(llm).verify(state)

        self.assertEqual(llm.messages, [])
        self.assertEqual(
            update["verification"].issues[0].reason_code,
            "legal_evidence_insufficient",
        )
        self.assertEqual(update["final_result"].issues, [])

    async def test_verifier_binds_only_supported_legal_evidence(self) -> None:
        state = state_with_plan()
        state["legal_evidence"] = [
            LegalEvidenceEntry(evidence_id="L1", evidence=legal_evidence())
        ]
        state["candidate_issues"] = [
            CandidateRiskIssue(
                candidate_id="R1",
                clause="付款条款",
                risk="依据民法典，应按约定履行付款义务。",
                severity="medium",
                evidence_ids=["E1"],
                legal_evidence_ids=["L1"],
                requires_legal_evidence=True,
                suggestion="建议依法明确付款期限。",
            )
        ]
        llm = RecordingVerifierLLM(
            {
                "candidate_id": "R1",
                "status": "supported",
                "supported_evidence_ids": ["E1"],
                "supported_legal_evidence_ids": ["L1"],
                "reason_code": "supported_by_contract_and_law",
                "retry_queries": [],
            }
        )

        update = await SemanticVerifier(llm).verify(state)

        self.assertIn("Legal Evidence", llm.messages[0])
        self.assertEqual(
            update["final_result"].issues[0].legal_evidence[0].article_id,
            "civil-code-509",
        )

if __name__ == "__main__":
    unittest.main()
