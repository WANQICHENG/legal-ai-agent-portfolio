import math
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from app.api.document import get_vector_store
from app.main import app
from app.rag.splitter import DocumentSplitter
from app.rag.vector_store import ChromaVectorStore


class DeterministicEmbeddings(Embeddings):
    """Small deterministic embedding used only for isolated tests."""

    _keywords = ("劳动", "合同", "违约", "工资", "保密", "租赁")

    def _embed(self, text: str) -> list[float]:
        vector = [float(text.count(keyword)) for keyword in self._keywords]
        vector.append(float(len(text) % 17) / 17.0)
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


class RagInfrastructureTests(unittest.TestCase):
    def test_text_is_split_into_multiple_chunks(self) -> None:
        source = Document(
            page_content="。".join(["这是劳动合同中的违约责任条款"] * 80),
            metadata={"source": "contract.txt"},
        )

        chunks = DocumentSplitter(chunk_size=120, chunk_overlap=20).split([source])

        self.assertGreater(len(chunks), 1)
        self.assertEqual(chunks[0].metadata["source"], "contract.txt")
        self.assertEqual(chunks[0].metadata["chunk_index"], 0)

    def test_vectors_are_persisted_and_searchable(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            embeddings = DeterministicEmbeddings()
            store = ChromaVectorStore(directory, embeddings, "persistence_test")
            store.add_documents(
                [
                    Document(
                        page_content="劳动合同约定了违约责任。",
                        metadata={"source": "labor.txt", "chunk_index": 0},
                    ),
                    Document(
                        page_content="房屋租赁合同约定每月租金。",
                        metadata={"source": "lease.txt", "chunk_index": 0},
                    ),
                ],
                user_id="user-a",
            )
            self.assertEqual(store.count, 2)

            reopened = ChromaVectorStore(directory, embeddings, "persistence_test")
            self.assertEqual(reopened.count, 2)
            results = reopened.similarity_search("劳动合同违约责任", user_id="user-a", limit=1)
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0].metadata["source"], "labor.txt")


class DocumentApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temporary_directory = tempfile.TemporaryDirectory()
        self.store = ChromaVectorStore(
            self._temporary_directory.name,
            DeterministicEmbeddings(),
            "api_test",
        )
        app.dependency_overrides[get_vector_store] = lambda: self.store
        self.client = TestClient(app)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        self._temporary_directory.cleanup()

    def test_txt_upload_is_split_and_stored(self) -> None:
        content = "\n".join(["劳动合同中的违约责任应当依法约定。"] * 120)

        response = self.client.post(
            "/documents/upload",
            headers={"X-Service-Token": "development-only-change-me", "X-User-Id": "user-a"},
            files={"file": ("labor-contract.txt", content.encode("utf-8"), "text/plain")},
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["filename"], "labor-contract.txt")
        self.assertGreater(payload["chunks"], 1)
        self.assertEqual(self.store.count, payload["chunks"])

    def test_search_returns_content_and_metadata(self) -> None:
        upload_response = self.client.post(
            "/documents/upload",
            headers={"X-Service-Token": "development-only-change-me", "X-User-Id": "user-a"},
            files={
                "file": (
                    "labor-contract.txt",
                    "劳动合同明确约定了违约责任和赔偿方式。".encode("utf-8"),
                    "text/plain",
                )
            },
        )
        self.assertEqual(upload_response.status_code, 200)

        response = self.client.post(
            "/documents/search",
            headers={"X-Service-Token": "development-only-change-me", "X-User-Id": "user-a"},
            json={"query": "劳动合同违约责任"},
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertGreater(len(payload), 0)
        self.assertIn("content", payload[0])
        self.assertIn("metadata", payload[0])
        self.assertEqual(payload[0]["metadata"]["source"], "labor-contract.txt")

    def test_unsupported_upload_is_rejected(self) -> None:
        response = self.client.post(
            "/documents/upload",
            headers={"X-Service-Token": "development-only-change-me", "X-User-Id": "user-a"},
            files={"file": ("contract.docx", b"not-a-docx", "application/octet-stream")},
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["detail"], "Only .txt and .pdf files are supported")


if __name__ == "__main__":
    unittest.main()

