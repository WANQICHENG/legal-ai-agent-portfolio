"""Persistent, user-isolated ChromaDB storage for document chunks."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

import chromadb
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

DEFAULT_COLLECTION_NAME = "legal_documents"


@dataclass(frozen=True)
class StoredDocument:
    document_id: str
    user_id: str
    filename: str
    uploaded_at: str | None
    chunk_count: int


@dataclass(frozen=True)
class ScoredDocument:
    document: Document
    score: float


class VectorDeletionError(RuntimeError):
    """Raised when Chroma still contains scoped chunks after deletion."""


class ChromaVectorStore:
    def __init__(self, persist_path: str, embeddings: Embeddings, collection_name: str = DEFAULT_COLLECTION_NAME) -> None:
        path = Path(persist_path).expanduser()
        path.mkdir(parents=True, exist_ok=True)
        self._embeddings = embeddings
        self._client = chromadb.PersistentClient(path=str(path))
        self._collection = self._client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    @property
    def count(self) -> int:
        return self._collection.count()

    def count_for_user(self, user_id: str) -> int:
        return len(
            self._collection.get(
                where={"user_id": _require_user_id(user_id)},
                include=[],
            ).get("ids")
            or []
        )

    def add_documents(
        self,
        documents: list[Document],
        user_id: str,
        document_id: str | None = None,
        filename: str | None = None,
        uploaded_at: str | None = None,
    ) -> str:
        owner = _require_user_id(user_id)
        if not documents:
            raise ValueError("No document chunks to store")
        stored_document_id = document_id or str(uuid4())
        stored_filename = filename or str(documents[0].metadata.get("source", "unknown"))
        stored_uploaded_at = uploaded_at or datetime.now(timezone.utc).isoformat()
        chunk_count = len(documents)
        texts = [document.page_content for document in documents]
        metadatas = [
            _sanitize_metadata(
                {
                    **document.metadata,
                    "document_id": stored_document_id,
                    "user_id": owner,
                    "filename": stored_filename,
                    "uploaded_at": stored_uploaded_at,
                    "chunk_count": chunk_count,
                }
            )
            for document in documents
        ]
        self._collection.add(
            ids=[f"{stored_document_id}:{index}" for index in range(chunk_count)],
            documents=texts,
            embeddings=self._embeddings.embed_documents(texts),
            metadatas=metadatas,
        )
        return stored_document_id

    def list_documents(self, user_id: str) -> list[StoredDocument]:
        owner = _require_user_id(user_id)
        metadatas = self._collection.get(
            where={"user_id": owner},
            include=["metadatas"],
        ).get("metadatas") or []
        grouped: dict[str, dict[str, Any]] = {}
        for metadata in metadatas:
            if not metadata or "document_id" not in metadata:
                continue
            document_id = str(metadata["document_id"])
            item = grouped.setdefault(
                document_id,
                {
                    "filename": str(metadata.get("filename") or metadata.get("source") or "unknown"),
                    "uploaded_at": metadata.get("uploaded_at"),
                    "chunk_count": 0,
                },
            )
            item["chunk_count"] += 1
        return sorted(
            [
                StoredDocument(
                    document_id=document_id,
                    user_id=owner,
                    filename=item["filename"],
                    uploaded_at=str(item["uploaded_at"]) if item["uploaded_at"] is not None else None,
                    chunk_count=item["chunk_count"],
                )
                for document_id, item in grouped.items()
            ],
            key=lambda item: item.uploaded_at or "",
            reverse=True,
        )

    def delete_document(self, document_id: str, user_id: str) -> int:
        where = {
            "$and": [
                {"document_id": document_id},
                {"user_id": _require_user_id(user_id)},
            ]
        }
        ids = self._collection.get(where=where, include=[]).get("ids") or []
        if not ids:
            return 0
        self._collection.delete(ids=ids)
        remaining_ids = self._collection.get(where=where, include=[]).get("ids") or []
        if remaining_ids:
            raise VectorDeletionError(
                "Scoped vector chunks remain after document deletion"
            )
        return len(ids)

    def similarity_search(
        self,
        query: str,
        user_id: str,
        limit: int = 5,
        document_id: str | None = None,
    ) -> list[Document]:
        return [
            result.document
            for result in self.similarity_search_with_score(
                query, user_id, limit, document_id
            )
        ]

    def similarity_search_with_score(
        self,
        query: str,
        user_id: str,
        limit: int = 5,
        document_id: str | None = None,
    ) -> list[ScoredDocument]:
        owner = _require_user_id(user_id)
        where = _scope_filter(owner, document_id)
        available = len(
            self._collection.get(where=where, include=[]).get("ids") or []
        )
        if available == 0:
            return []
        result = self._collection.query(
            query_embeddings=[self._embeddings.embed_query(query)],
            where=where,
            n_results=min(limit, available),
            include=["documents", "metadatas", "distances"],
        )
        documents = result.get("documents") or [[]]
        metadatas = result.get("metadatas") or [[]]
        distances = result.get("distances") or [[]]
        return [
            ScoredDocument(
                document=Document(page_content=content, metadata=metadata or {}),
                score=max(-1.0, min(1.0, 1.0 - float(distance))),
            )
            for content, metadata, distance in zip(
                documents[0],
                metadatas[0],
                distances[0],
                strict=True,
            )
        ]


def _sanitize_metadata(metadata: dict[str, Any]) -> dict[str, str | int | float | bool]:
    """Keep only scalar values supported by Chroma and omit absent values."""
    return {
        key: value
        for key, value in metadata.items()
        if value is not None and isinstance(value, (str, int, float, bool))
    }


def _require_user_id(user_id: str) -> str:
    owner = str(user_id).strip()
    if not owner:
        raise ValueError("user_id is required")
    return owner


def _scope_filter(
    user_id: str,
    document_id: str | None,
) -> dict[str, Any]:
    if document_id is None:
        return {"user_id": user_id}
    scoped_document_id = str(document_id).strip()
    if not scoped_document_id:
        raise ValueError("document_id must not be blank")
    return {
        "$and": [
            {"user_id": user_id},
            {"document_id": scoped_document_id},
        ]
    }
