"""End-to-end retrieval boundary tests for single-contract review."""

from __future__ import annotations

import json
import tempfile
import unittest
from unittest.mock import AsyncMock

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from app.rag.retriever import DocumentRetriever
from app.rag.vector_store import ChromaVectorStore
from app.services.llm_service import LLMService
from app.skill.bootstrap import ensure_contract_review_skill
from app.skill.executor import SkillExecutor


class ScopeEmbeddings(Embeddings):
    """Small deterministic embeddings; filtering, not ranking, is under test."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return [
            float(text.count("付款")),
            float(text.count("90")),
            float(text.count("30")),
            1.0,
        ]


def model_report_json() -> str:
    return json.dumps(
        {
            "summary": "付款期限需要进一步审查。",
            "risk_level": "medium",
            "issues": [
                {
                    "clause": "付款期限",
                    "risk": "付款期限可能影响资金周转。",
                    "severity": "medium",
                    "evidence_ids": ["E1"],
                    "suggestion": "结合履约安排确认付款期限。",
                }
            ],
            "recommendations": ["复核付款及逾期责任条款。"],
        },
        ensure_ascii=False,
    )


class ContractReviewDocumentScopeTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = ChromaVectorStore(
            self.temp_dir.name,
            ScopeEmbeddings(),
            "contract_review_document_scope",
        )
        self.store.add_documents(
            [
                Document(
                    page_content="付款期限为验收后 90 日。",
                    metadata={"page": 4, "chunk_index": 7},
                )
            ],
            user_id="user-1",
            document_id="doc-A",
            filename="contract-a.pdf",
        )
        self.store.add_documents(
            [
                Document(
                    page_content="付款期限为验收后 30 日。",
                    metadata={"page": 2, "chunk_index": 3},
                )
            ],
            user_id="user-1",
            document_id="doc-B",
            filename="contract-b.pdf",
        )
        self.store.add_documents(
            [
                Document(
                    page_content="另一用户的付款期限为 15 日。",
                    metadata={"page": 8, "chunk_index": 1},
                )
            ],
            user_id="user-2",
            document_id="doc-C",
            filename="contract-c.pdf",
        )
        self.retriever = DocumentRetriever(self.store)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    async def test_same_user_multiple_documents_are_isolated(self) -> None:
        evidence = self.retriever.search_evidence(
            "付款期限",
            "user-1",
            5,
            "doc-A",
        )

        self.assertEqual(len(evidence), 1)
        self.assertEqual(evidence[0].document_id, "doc-A")
        self.assertNotIn("30 日", evidence[0].quote)
        self.assertEqual(evidence[0].quote, "付款期限为验收后 90 日。")
        self.assertEqual(evidence[0].page, 4)
        self.assertEqual(evidence[0].chunk_index, 7)

    async def test_user_and_document_must_both_match(self) -> None:
        self.assertEqual(
            self.retriever.search_evidence("付款期限", "user-2", 5, "doc-A"),
            [],
        )
        self.assertEqual(
            self.retriever.search_evidence("付款期限", "user-1", 5, "missing"),
            [],
        )

    async def test_executor_sources_only_contain_current_document(self) -> None:
        llm_service = AsyncMock(spec=LLMService)
        llm_service.chat_json.return_value = model_report_json()

        result = await SkillExecutor(self.retriever, llm_service).execute(
            ensure_contract_review_skill(),
            "请审查付款期限风险",
            {"user_id": "user-1", "document_id": "doc-A", "top_k": 5},
        )

        self.assertEqual(
            {source["document_id"] for source in result.sources},
            {"doc-A"},
        )
        bound = result.analysis.issues[0].evidence[0]
        self.assertEqual(bound.document_id, "doc-A")
        self.assertEqual(bound.quote, "付款期限为验收后 90 日。")
        self.assertEqual(bound.page, 4)
        self.assertEqual(bound.chunk_index, 7)
        llm_service.chat_json.assert_awaited_once()

    async def test_missing_current_document_does_not_call_deepseek(self) -> None:
        llm_service = AsyncMock(spec=LLMService)

        result = await SkillExecutor(self.retriever, llm_service).execute(
            ensure_contract_review_skill(),
            "请审查付款期限风险",
            {"user_id": "user-1", "document_id": "missing", "top_k": 5},
        )

        self.assertEqual(result.analysis.risk_level, "unknown")
        self.assertEqual(result.analysis.sources, [])
        llm_service.chat.assert_not_awaited()
        llm_service.chat_json.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
