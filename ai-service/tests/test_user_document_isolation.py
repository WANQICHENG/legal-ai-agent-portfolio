import math
import tempfile
import unittest

from fastapi.testclient import TestClient
from langchain_core.embeddings import Embeddings

from app.api.document import get_vector_store
from app.main import app
from app.rag.vector_store import ChromaVectorStore


class IsolationEmbeddings(Embeddings):
    def _embed(self, text: str) -> list[float]:
        values = [float(text.count(term)) for term in ("合同", "违约", "租赁")]
        values.append(float(len(text) % 11) / 11.0)
        norm = math.sqrt(sum(value * value for value in values)) or 1.0
        return [value / norm for value in values]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


class UserDocumentIsolationTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = ChromaVectorStore(
            self.temp_dir.name,
            IsolationEmbeddings(),
            "user_isolation_test",
        )
        app.dependency_overrides[get_vector_store] = lambda: self.store
        self.client = TestClient(app)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        self.temp_dir.cleanup()

    def _upload(self, user_id: str, filename: str, content: str) -> dict:
        response = self.client.post(
            "/documents/upload",
            headers={"X-Service-Token": "development-only-change-me", "X-User-Id": user_id},
            files={"file": (filename, content.encode("utf-8"), "text/plain")},
        )
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_user_b_cannot_retrieve_user_a_document(self) -> None:
        self._upload("user-a", "a-contract.txt", "合同约定逾期付款应承担违约责任。")

        user_a = self.client.post(
            "/documents/search",
            headers={"X-Service-Token": "development-only-change-me", "X-User-Id": "user-a"},
            json={"query": "合同违约责任"},
        )
        user_b = self.client.post(
            "/documents/search",
            headers={"X-Service-Token": "development-only-change-me", "X-User-Id": "user-b"},
            json={"query": "合同违约责任"},
        )

        self.assertGreater(len(user_a.json()), 0)
        self.assertTrue(all(item["metadata"]["user_id"] == "user-a" for item in user_a.json()))
        self.assertEqual(user_b.json(), [])

    def test_delete_requires_both_document_and_owner(self) -> None:
        a_document = self._upload("user-a", "a.txt", "用户A合同违约条款。")
        b_document = self._upload("user-b", "b.txt", "用户B租赁合同条款。")

        denied = self.client.delete(
            f"/documents/{a_document['document_id']}",
            headers={"X-Service-Token": "development-only-change-me", "X-User-Id": "user-b"},
        )
        self.assertEqual(denied.status_code, 404)
        self.assertEqual(len(self.client.get("/documents",
            headers={"X-Service-Token": "development-only-change-me", "X-User-Id": "user-a"}).json()), 1)

        deleted = self.client.delete(
            f"/documents/{a_document['document_id']}",
            headers={"X-Service-Token": "development-only-change-me", "X-User-Id": "user-a"},
            params={"user_id": "user-a"},
        )
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(self.client.get("/documents",
            headers={"X-Service-Token": "development-only-change-me", "X-User-Id": "user-a"}).json(), [])
        user_b_documents = self.client.get("/documents",
            headers={"X-Service-Token": "development-only-change-me", "X-User-Id": "user-b"}).json()
        self.assertEqual([item["document_id"] for item in user_b_documents], [b_document["document_id"]])


if __name__ == "__main__":
    unittest.main()
