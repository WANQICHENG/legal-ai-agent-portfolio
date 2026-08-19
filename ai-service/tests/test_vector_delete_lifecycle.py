import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from fastapi.testclient import TestClient
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from app.api.document import get_vector_store
from app.core.config import AI_SERVICE_ENV_FILE, AI_SERVICE_ROOT, Settings
from app.main import app
from app.rag.vector_store import ChromaVectorStore, VectorDeletionError


class LifecycleEmbeddings(Embeddings):
    def _embed(self, text: str) -> list[float]:
        vector = [float(text.count(term)) for term in ("合同", "付款", "违约")]
        vector.append(float(len(text) % 7) / 7.0)
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


class VectorDeleteLifecycleTest(unittest.TestCase):
    def test_scoped_delete_is_persistent_and_leaves_other_documents_untouched(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = ChromaVectorStore(
                directory,
                LifecycleEmbeddings(),
                "delete_lifecycle",
            )
            store.add_documents(
                [
                    Document(page_content="用户一合同付款条款"),
                    Document(page_content="用户一合同违约条款"),
                ],
                user_id="1",
                document_id="doc-a",
                filename="a.txt",
            )
            store.add_documents(
                [Document(page_content="用户一其他合同")],
                user_id="1",
                document_id="doc-b",
                filename="b.txt",
            )
            store.add_documents(
                [Document(page_content="用户二合同")],
                user_id="2",
                document_id="doc-c",
                filename="c.txt",
            )

            self.assertEqual(store.delete_document("doc-a", "1"), 2)
            self.assertEqual(
                store._collection.get(
                    where={
                        "$and": [
                            {"document_id": "doc-a"},
                            {"user_id": "1"},
                        ]
                    },
                    include=[],
                )["ids"],
                [],
            )
            self.assertEqual(store.delete_document("doc-a", "1"), 0)

            reopened = ChromaVectorStore(
                directory,
                LifecycleEmbeddings(),
                "delete_lifecycle",
            )
            self.assertEqual(
                [item.document_id for item in reopened.list_documents("1")],
                ["doc-b"],
            )
            self.assertEqual(
                [item.document_id for item in reopened.list_documents("2")],
                ["doc-c"],
            )

    def test_delete_raises_if_scoped_chunks_remain(self) -> None:
        collection = Mock()
        collection.get.side_effect = [
            {"ids": ["doc-a:0"]},
            {"ids": ["doc-a:0"]},
        ]
        store = ChromaVectorStore.__new__(ChromaVectorStore)
        store._collection = collection

        with self.assertRaises(VectorDeletionError):
            store.delete_document("doc-a", "1")

        collection.delete.assert_called_once_with(ids=["doc-a:0"])

    def test_api_does_not_report_success_when_vector_delete_is_unverified(self) -> None:
        store = Mock(spec=ChromaVectorStore)
        store.delete_document.side_effect = VectorDeletionError("chunks remain")
        app.dependency_overrides[get_vector_store] = lambda: store
        try:
            response = TestClient(app).delete(
                "/documents/doc-a",
                headers={
                    "X-Service-Token": "development-only-change-me",
                    "X-User-Id": "1",
                },
            )
        finally:
            app.dependency_overrides.clear()

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json()["detail"],
            "Document deletion temporarily unavailable",
        )


class VectorStorePathConfigTest(unittest.TestCase):
    def test_relative_and_blank_paths_are_anchored_to_ai_service_root(self) -> None:
        blank = Settings(_env_file=None, vector_db_path="")
        relative = Settings(_env_file=None, vector_db_path="./data/chroma")

        self.assertEqual(Path(blank.vector_db_path), AI_SERVICE_ROOT)
        self.assertEqual(
            Path(relative.vector_db_path),
            (AI_SERVICE_ROOT / "data/chroma").resolve(),
        )
        self.assertEqual(Path(Settings.model_config["env_file"]), AI_SERVICE_ENV_FILE)


if __name__ == "__main__":
    unittest.main()
