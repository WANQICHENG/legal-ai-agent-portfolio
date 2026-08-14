import math
import tempfile
import unittest

from langchain_core.embeddings import Embeddings

from app.rag.vector_store import ChromaVectorStore
from app.services.document_processing_service import DocumentProcessingService


class ProcessingEmbeddings(Embeddings):
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        values = [float(text.count("合同")), float(text.count("违约")), 0.2]
        norm = math.sqrt(sum(value * value for value in values)) or 1.0
        return [value / norm for value in values]


class DocumentProcessingServiceTest(unittest.IsolatedAsyncioTestCase):
    async def test_process_reads_splits_and_persists_with_requested_id(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = ChromaVectorStore(directory, ProcessingEmbeddings(), "processing_service")
            service = DocumentProcessingService(store)

            document_id, chunks = await service.process(
                filename="contract.txt",
                content=("合同违约责任。" * 400).encode("utf-8"),
                user_id="user-a",
                document_id="backend-doc-1",
            )

            self.assertEqual(document_id, "backend-doc-1")
            self.assertGreater(chunks, 1)
            results = store.similarity_search("合同违约", "user-a", 3)
            self.assertGreater(len(results), 0)
            self.assertTrue(all(item.metadata["document_id"] == "backend-doc-1" for item in results))
            self.assertEqual(store.similarity_search("合同违约", "user-b", 3), [])


if __name__ == "__main__":
    unittest.main()
