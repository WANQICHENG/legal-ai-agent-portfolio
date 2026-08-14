import math
import tempfile
import unittest
from unittest.mock import Mock

from fastapi.testclient import TestClient
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from app.api.document import get_vector_store
from app.api.rag_chat import get_retriever
from app.main import app
from app.rag.retriever import DocumentRetriever
from app.rag.vector_store import ChromaVectorStore, ScoredDocument


class DeterministicEmbeddings(Embeddings):
    _keywords = ("劳动", "合同", "违约", "租赁")

    def _embed(self, text: str) -> list[float]:
        vector = [float(text.count(keyword)) for keyword in self._keywords]
        vector.append(float(len(text) % 13) / 13.0)
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


class DocumentManagementApiTest(unittest.TestCase):
    def setUp(self) -> None:
        self._temporary_directory = tempfile.TemporaryDirectory()
        self.store = ChromaVectorStore(
            self._temporary_directory.name,
            DeterministicEmbeddings(),
            "document_management_test",
        )
        app.dependency_overrides[get_vector_store] = lambda: self.store
        self.client = TestClient(app)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        self._temporary_directory.cleanup()

    def _upload(self, filename: str, content: str) -> dict:
        response = self.client.post(
            "/documents/upload",
            headers={"X-Service-Token": "development-only-change-me", "X-User-Id": "user-a"},
            files={"file": (filename, content.encode("utf-8"), "text/plain")},
        )
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_list_returns_document_metadata(self) -> None:
        upload = self._upload(
            "labor-contract.txt",
            "\n".join(["劳动合同约定违约责任。"] * 120),
        )

        response = self.client.get("/documents",
            headers={"X-Service-Token": "development-only-change-me", "X-User-Id": "user-a"}, params={"user_id": "user-a"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 1)
        item = response.json()[0]
        self.assertEqual(item["document_id"], upload["document_id"])
        self.assertEqual(item["filename"], "labor-contract.txt")
        self.assertEqual(item["chunk_count"], upload["chunks"])
        self.assertIsNotNone(item["uploaded_at"])

        stored = self.store._collection.get(
            where={"document_id": upload["document_id"]},
            include=["metadatas"],
        )
        for metadata in stored["metadatas"]:
            self.assertEqual(metadata["filename"], "labor-contract.txt")
            self.assertEqual(metadata["chunk_count"], upload["chunks"])
            self.assertIsNotNone(metadata["uploaded_at"])

    def test_delete_removes_all_document_vectors_only(self) -> None:
        first = self._upload("first.txt", "劳动合同违约责任。")
        second = self._upload("second.txt", "租赁合同租金责任。")
        first_chunks = first["chunks"]
        total_chunks = self.store.count

        response = self.client.delete(f"/documents/{first['document_id']}",
            headers={"X-Service-Token": "development-only-change-me", "X-User-Id": "user-a"}, params={"user_id": "user-a"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["deleted_chunks"], first_chunks)
        self.assertEqual(self.store.count, total_chunks - first_chunks)
        documents = self.client.get("/documents",
            headers={"X-Service-Token": "development-only-change-me", "X-User-Id": "user-a"}, params={"user_id": "user-a"}).json()
        self.assertEqual(
            [document["document_id"] for document in documents],
            [second["document_id"]],
        )

    def test_delete_unknown_document_returns_404(self) -> None:
        response = self.client.delete("/documents/unknown-document",
            headers={"X-Service-Token": "development-only-change-me", "X-User-Id": "user-a"}, params={"user_id": "user-a"})

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["detail"], "Document not found")


class RagDebugApiTest(unittest.TestCase):
    def setUp(self) -> None:
        self.retriever = Mock(spec=DocumentRetriever)
        app.dependency_overrides[get_retriever] = lambda: self.retriever
        self.client = TestClient(app)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def test_debug_search_returns_query_scores_and_metadata(self) -> None:
        self.retriever.search_with_score.return_value = [
            ScoredDocument(
                document=Document(
                    page_content="劳动合同中的违约责任条款。",
                    metadata={"source": "labor.txt", "chunk_index": 1},
                ),
                score=0.91,
            )
        ]

        response = self.client.post(
            "/rag/search/debug",
            headers={"X-Service-Token": "development-only-change-me", "X-User-Id": "user-a"},
            json={"query": "违约责任", "top_k": 3},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "query": "违约责任",
                "top_k": 3,
                "results": [
                    {
                        "score": 0.91,
                        "content": "劳动合同中的违约责任条款。",
                        "metadata": {"source": "labor.txt", "chunk_index": 1},
                    }
                ],
            },
        )
        self.retriever.search_with_score.assert_called_once_with("违约责任", "user-a", 3)


if __name__ == "__main__":
    unittest.main()

