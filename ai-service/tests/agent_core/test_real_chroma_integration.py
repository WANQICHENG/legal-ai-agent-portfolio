from __future__ import annotations

import json
import tempfile
import unittest

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from app.agent_core.report_adapter import AgentReportAdapter
from app.agent_core.runner import AgentCoreRunner
from app.rag.retriever import DocumentRetriever
from app.rag.vector_store import ChromaVectorStore


class ScopeEmbeddings(Embeddings):
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return [
            float(text.count("付款")),
            float(text.count("90")),
            float(text.count("30")),
            1.0,
        ]


class SequenceLLM:
    def __init__(self, responses: list[dict[str, object]]) -> None:
        self.responses = list(responses)
        self.messages: list[str] = []

    async def chat_json(
        self, message: str, *, max_tokens: int = 4096, timeout_seconds: float = 60.0
    ) -> str:
        self.messages.append(message)
        return json.dumps(self.responses.pop(0), ensure_ascii=False)


def plan() -> dict[str, object]:
    return {
        "intent": "contract_review",
        "party_role": None,
        "jurisdiction": "中国",
        "review_scope": ["payment"],
        "assumptions": [],
        "missing_context": [],
        "steps": [
            {"tool": "contract_metadata", "purpose": "确认合同元数据"},
            {
                "tool": "contract_evidence_search",
                "purpose": "检索付款期限",
                "query": "付款期限",
                "top_k": 5,
            },
        ],
    }


def candidate() -> dict[str, object]:
    return {
        "issues": [
            {
                "clause": "付款条款",
                "risk": "九十日付款期限可能影响资金周转",
                "severity": "medium",
                "evidence_ids": ["E1"],
                "suggestion": "结合履约安排协商付款期限",
                "risk_category": "PAYMENT_RISK",
            }
        ]
    }


def supported() -> dict[str, object]:
    return {
        "candidate_id": "R1",
        "status": "supported",
        "supported_evidence_ids": ["E1"],
        "reason_code": "evidence_directly_supports_claim",
        "retry_queries": [],
    }


class RealChromaAgentWiringTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = ChromaVectorStore(
            self.temp_dir.name,
            ScopeEmbeddings(),
            "agent_core_real_wiring",
        )
        self.store.add_documents(
            [
                Document(
                    page_content="甲方应在验收后 90 日内支付全部款项。",
                    metadata={"page": 4, "chunk_index": 7},
                )
            ],
            user_id="1",
            document_id="doc-A",
            filename="gold-a.pdf",
        )
        self.store.add_documents(
            [
                Document(
                    page_content="甲方应在验收后 30 日内支付全部款项。",
                    metadata={"page": 2, "chunk_index": 3},
                )
            ],
            user_id="1",
            document_id="doc-B",
            filename="other-b.pdf",
        )
        self.store.add_documents(
            [
                Document(
                    page_content="另一用户合同约定 15 日付款。",
                    metadata={"page": 8, "chunk_index": 1},
                )
            ],
            user_id="2",
            document_id="doc-C",
            filename="other-user.pdf",
        )
        self.retriever = DocumentRetriever(self.store)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    async def test_real_chroma_same_user_document_scope_and_report_sources(self) -> None:
        llm = SequenceLLM([plan(), candidate(), supported()])
        runner = AgentCoreRunner.from_services(
            retriever=self.retriever,
            llm_service=llm,  # type: ignore[arg-type]
            run_id_factory=lambda: "real-chroma-run",
        )

        verified = await runner.run(
            user_id=1,
            document_id="doc-A",
            question="审查付款期限风险",
        )
        report = AgentReportAdapter().from_verified(
            verified,
            expected_document_id="doc-A",
        )

        bound = report.issues[0].evidence[0]
        self.assertEqual(bound.document_id, "doc-A")
        self.assertEqual(bound.filename, "gold-a.pdf")
        self.assertEqual(bound.page, 4)
        self.assertEqual(bound.chunk_index, 7)
        self.assertIn("90 日", bound.quote)
        self.assertNotIn("30 日", bound.quote)
        self.assertEqual({source["document_id"] for source in report.sources}, {"doc-A"})
        self.assertEqual(len(llm.messages), 3)

    async def test_cross_user_document_pair_returns_empty_verified_report(self) -> None:
        llm = SequenceLLM([plan()])
        runner = AgentCoreRunner.from_services(
            retriever=self.retriever,
            llm_service=llm,  # type: ignore[arg-type]
        )

        verified = await runner.run(
            user_id=2,
            document_id="doc-A",
            question="审查付款期限风险",
        )
        report = AgentReportAdapter().from_verified(
            verified,
            expected_document_id="doc-A",
        )

        self.assertEqual(verified.issues, [])
        self.assertEqual(report.issues, [])
        self.assertEqual(report.sources, [])
        self.assertEqual(len(llm.messages), 1)


if __name__ == "__main__":
    unittest.main()
