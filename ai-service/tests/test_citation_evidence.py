"""Citation v1 tests for page-aware contract evidence metadata."""

from __future__ import annotations

import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from app.rag.loader import load_document
from app.rag.retriever import DocumentRetriever, document_to_contract_evidence
from app.rag.splitter import DocumentSplitter
from app.rag.vector_store import ChromaVectorStore


class ConstantEmbeddings(Embeddings):
    """Local deterministic embeddings that require no model download."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return [1.0, float(len(text) % 7) / 7.0]


class FakePdfPage:
    def __init__(self, text: str | None) -> None:
        self._text = text

    def extract_text(self) -> str | None:
        return self._text


def load_fake_pdf(*pages: str | None) -> list[Document]:
    reader = SimpleNamespace(pages=[FakePdfPage(text) for text in pages])
    with patch("app.rag.loader.PdfReader", return_value=reader):
        return load_document("review-contract.pdf", b"fake-pdf-content")


class PageAwareIngestionTest(unittest.TestCase):
    def test_pdf_pages_use_one_based_numbers_and_skip_blank_pages(self) -> None:
        documents = load_fake_pdf("第一页合同条款", "   ", "第三页违约条款")

        self.assertEqual([document.metadata["page"] for document in documents], [1, 3])
        self.assertTrue(all(document.metadata["filename"] == "review-contract.pdf" for document in documents))
        self.assertTrue(all(document.metadata["file_type"] == "pdf" for document in documents))

    def test_chunks_from_same_pdf_page_keep_the_same_page(self) -> None:
        documents = load_fake_pdf("。".join(["本页包含合同违约责任"] * 40))

        chunks = DocumentSplitter(chunk_size=80, chunk_overlap=10).split(documents)

        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(chunk.metadata["page"] == 1 for chunk in chunks))
        self.assertTrue(all(chunk.metadata["filename"] == "review-contract.pdf" for chunk in chunks))

    def test_chunk_index_is_global_across_pdf_pages(self) -> None:
        documents = load_fake_pdf(
            "。".join(["第一页合同条款"] * 20),
            "。".join(["第二页责任条款"] * 20),
        )

        chunks = DocumentSplitter(chunk_size=70, chunk_overlap=10).split(documents)

        self.assertEqual(
            [chunk.metadata["chunk_index"] for chunk in chunks],
            list(range(len(chunks))),
        )
        self.assertIn(1, {chunk.metadata["page"] for chunk in chunks})
        self.assertIn(2, {chunk.metadata["page"] for chunk in chunks})

    def test_chroma_keeps_pdf_page_and_omits_txt_none_page(self) -> None:
        pdf_chunks = DocumentSplitter(chunk_size=200, chunk_overlap=20).split(
            load_fake_pdf("第一页合同内容", "第二页违约责任")
        )
        txt_chunks = DocumentSplitter(chunk_size=200, chunk_overlap=20).split(
            load_document("notes.txt", "TXT合同内容".encode("utf-8"))
        )

        with tempfile.TemporaryDirectory() as directory:
            store = ChromaVectorStore(directory, ConstantEmbeddings(), "citation_metadata")
            store.add_documents(
                pdf_chunks,
                user_id="user-a",
                document_id="pdf-doc",
                filename="review-contract.pdf",
            )
            store.add_documents(
                txt_chunks,
                user_id="user-a",
                document_id="txt-doc",
                filename="notes.txt",
            )

            pdf_metadata = store._collection.get(
                where={"document_id": "pdf-doc"},
                include=["metadatas"],
            )["metadatas"]
            txt_metadata = store._collection.get(
                where={"document_id": "txt-doc"},
                include=["metadatas"],
            )["metadatas"]

        self.assertEqual({metadata["page"] for metadata in pdf_metadata}, {1, 2})
        self.assertTrue(all(metadata["user_id"] == "user-a" for metadata in pdf_metadata))
        self.assertTrue(all(metadata["file_type"] == "pdf" for metadata in pdf_metadata))
        self.assertNotIn("page", txt_metadata[0])

    def test_txt_contract_evidence_page_is_none(self) -> None:
        document = load_document("contract.txt", "合同原文".encode("utf-8"))[0]
        document.metadata.update({"document_id": "txt-doc", "chunk_index": 0})

        evidence = document_to_contract_evidence(document)

        self.assertIsNone(evidence.page)
        self.assertEqual(evidence.filename, "contract.txt")


class ContractEvidenceRetrieverTest(unittest.TestCase):
    def test_retriever_uses_verbatim_page_content_as_quote(self) -> None:
        vector_store = Mock(spec=ChromaVectorStore)
        vector_store.similarity_search.return_value = [
            Document(
                page_content="合同原文中的真实违约责任条款。",
                metadata={
                    "document_id": "pdf-doc",
                    "filename": "contract.pdf",
                    "page": 4,
                    "chunk_index": 7,
                },
            )
        ]

        evidence = DocumentRetriever(vector_store).search_evidence(
            "违约责任",
            "user-a",
            3,
        )

        self.assertEqual(evidence[0].quote, "合同原文中的真实违约责任条款。")
        self.assertEqual(evidence[0].page, 4)
        vector_store.similarity_search.assert_called_once_with(
            query="违约责任",
            user_id="user-a",
            limit=3,
        )

    def test_legacy_metadata_without_page_maps_to_none(self) -> None:
        legacy_document = Document(
            page_content="旧格式合同切片",
            metadata={
                "document_id": "legacy-doc",
                "source": "legacy.txt",
                "chunk_index": 2,
            },
        )

        evidence = document_to_contract_evidence(legacy_document)

        self.assertIsNone(evidence.page)
        self.assertEqual(evidence.filename, "legacy.txt")
        self.assertEqual(evidence.quote, legacy_document.page_content)


if __name__ == "__main__":
    unittest.main()
