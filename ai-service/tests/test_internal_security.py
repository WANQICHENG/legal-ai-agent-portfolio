import math
import tempfile
import unittest

from fastapi.testclient import TestClient
from langchain_core.embeddings import Embeddings

from app.api.document import get_vector_store
from app.main import app
from app.rag.vector_store import ChromaVectorStore

TOKEN = "development-only-change-me"


class SecurityEmbeddings(Embeddings):
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        values = [float(text.count("合同")), float(text.count("违约")), 0.1]
        norm = math.sqrt(sum(value * value for value in values)) or 1.0
        return [value / norm for value in values]


class InternalServiceSecurityTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = ChromaVectorStore(self.temp_dir.name, SecurityEmbeddings(), "internal_security")
        app.dependency_overrides[get_vector_store] = lambda: self.store
        self.client = TestClient(app)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        self.temp_dir.cleanup()

    def test_missing_service_token_is_rejected(self) -> None:
        response = self.client.post(
            "/documents/search",
            headers={"X-User-Id": "user-a"},
            json={"query": "合同"},
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json(), {"detail": "Unauthorized"})

    def test_wrong_service_token_is_rejected(self) -> None:
        response = self.client.post(
            "/documents/search",
            headers={"X-Service-Token": "wrong", "X-User-Id": "user-a"},
            json={"query": "合同"},
        )
        self.assertEqual(response.status_code, 401)

    def test_correct_token_requires_user_header(self) -> None:
        response = self.client.post(
            "/documents/search",
            headers={"X-Service-Token": TOKEN},
            json={"query": "合同"},
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["detail"], "Missing internal user identity")

    def test_header_user_id_overrides_untrusted_body_and_preserves_isolation(self) -> None:
        upload = self.client.post(
            "/documents/upload",
            headers={"X-Service-Token": TOKEN, "X-User-Id": "user-a"},
            files={"file": ("a.txt", "合同约定违约责任。".encode(), "text/plain")},
        )
        self.assertEqual(upload.status_code, 200)

        user_a = self.client.post(
            "/documents/search",
            headers={"X-Service-Token": TOKEN, "X-User-Id": "user-a"},
            json={"query": "合同违约", "user_id": "user-b"},
        )
        user_b = self.client.post(
            "/documents/search",
            headers={"X-Service-Token": TOKEN, "X-User-Id": "user-b"},
            json={"query": "合同违约", "user_id": "user-a"},
        )

        self.assertGreater(len(user_a.json()), 0)
        self.assertTrue(all(item["metadata"]["user_id"] == "user-a" for item in user_a.json()))
        self.assertEqual(user_b.json(), [])


if __name__ == "__main__":
    unittest.main()
