"""User-scoped retrieval boundary exposed to RAG APIs."""

from langchain_core.documents import Document
from app.rag.vector_store import ChromaVectorStore, ScoredDocument


class DocumentRetriever:
    def __init__(self, vector_store: ChromaVectorStore) -> None:
        self._vector_store = vector_store

    def search(self, query: str, user_id: str, limit: int = 5) -> list[Document]:
        return self._vector_store.similarity_search(query=query, user_id=user_id, limit=limit)

    def search_with_score(self, query: str, user_id: str, limit: int = 5) -> list[ScoredDocument]:
        return self._vector_store.similarity_search_with_score(query=query, user_id=user_id, limit=limit)

