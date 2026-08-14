"""Reusable document ingestion pipeline for internal upload requests."""

from __future__ import annotations

from starlette.concurrency import run_in_threadpool

from app.rag.loader import load_document
from app.rag.splitter import DocumentSplitter
from app.rag.vector_store import ChromaVectorStore


class DocumentProcessingService:
    def __init__(self, vector_store: ChromaVectorStore) -> None:
        self._vector_store = vector_store

    async def process(
        self,
        *,
        filename: str,
        content: bytes,
        user_id: str,
        document_id: str | None = None,
    ) -> tuple[str, int]:
        documents = await run_in_threadpool(load_document, filename, content)
        chunks = await run_in_threadpool(DocumentSplitter().split, documents)
        stored_id = await run_in_threadpool(
            self._vector_store.add_documents,
            chunks,
            user_id,
            document_id,
            filename,
        )
        return stored_id, len(chunks)
