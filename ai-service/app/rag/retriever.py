"""User- and optional document-scoped retrieval boundary exposed to RAG APIs."""

from typing import Any

from langchain_core.documents import Document

from app.rag.vector_store import ChromaVectorStore, ScoredDocument
from app.schemas.evidence import ContractEvidence


class DocumentRetriever:
    def __init__(self, vector_store: ChromaVectorStore) -> None:
        self._vector_store = vector_store

    @property
    def vector_store(self) -> ChromaVectorStore:
        """Expose the existing store for dependency wiring, not query scoping."""

        return self._vector_store

    def search(
        self,
        query: str,
        user_id: str,
        limit: int = 5,
        document_id: str | None = None,
    ) -> list[Document]:
        if document_id is None:
            return self._vector_store.similarity_search(
                query=query,
                user_id=user_id,
                limit=limit,
            )
        return self._vector_store.similarity_search(
            query=query,
            user_id=user_id,
            limit=limit,
            document_id=document_id,
        )

    def search_with_score(
        self,
        query: str,
        user_id: str,
        limit: int = 5,
        document_id: str | None = None,
    ) -> list[ScoredDocument]:
        if document_id is None:
            return self._vector_store.similarity_search_with_score(
                query=query,
                user_id=user_id,
                limit=limit,
            )
        return self._vector_store.similarity_search_with_score(
            query=query,
            user_id=user_id,
            limit=limit,
            document_id=document_id,
        )

    def search_evidence(
        self,
        query: str,
        user_id: str,
        limit: int = 5,
        document_id: str | None = None,
    ) -> list[ContractEvidence]:
        """Return retrieved chunks within the requested user/document scope."""
        return [
            document_to_contract_evidence(document)
            for document in self.search(
                query=query,
                user_id=user_id,
                limit=limit,
                document_id=document_id,
            )
        ]


def document_to_contract_evidence(document: Document) -> ContractEvidence:
    """Map stored or legacy chunk metadata without generating evidence text."""
    metadata = document.metadata
    return ContractEvidence(
        document_id=_metadata_string(metadata, "document_id"),
        filename=_metadata_string(metadata, "filename")
        or _metadata_string(metadata, "source", "unknown"),
        page=_metadata_page(metadata),
        chunk_index=_metadata_non_negative_int(metadata, "chunk_index"),
        quote=document.page_content,
    )


def _metadata_string(metadata: dict[str, Any], key: str, default: str = "") -> str:
    value = metadata.get(key)
    return str(value) if value is not None else default


def _metadata_page(metadata: dict[str, Any]) -> int | None:
    value = metadata.get("page")
    if isinstance(value, bool):
        return None
    if isinstance(value, int) and value > 0:
        return value
    if isinstance(value, float) and value.is_integer() and value > 0:
        return int(value)
    return None


def _metadata_non_negative_int(metadata: dict[str, Any], key: str) -> int:
    value = metadata.get(key)
    if isinstance(value, bool):
        return 0
    if isinstance(value, int) and value >= 0:
        return value
    if isinstance(value, float) and value.is_integer() and value >= 0:
        return int(value)
    return 0
