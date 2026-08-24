"""Chroma storage dedicated exclusively to public legal articles."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Sequence

import chromadb
from langchain_core.embeddings import Embeddings


LEGAL_COLLECTION_NAME = "legal_laws"
DEFAULT_LEGAL_PERSIST_PATH = "./data/legal_chroma"


class LegalVectorStore:
    """Own the isolated legal_laws collection and injected Embeddings adapter."""

    def __init__(
        self,
        persist_path: str | Path = DEFAULT_LEGAL_PERSIST_PATH,
        *,
        embeddings: Embeddings,
        client: Any | None = None,
    ) -> None:
        self._embeddings = embeddings
        if client is None:
            path = Path(persist_path).expanduser()
            path.mkdir(parents=True, exist_ok=True)
            client = chromadb.PersistentClient(path=str(path))
        self._client = client
        self._collection = self._client.get_or_create_collection(
            name=LEGAL_COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

    @property
    def collection_name(self) -> str:
        return LEGAL_COLLECTION_NAME

    @property
    def count(self) -> int:
        return self._collection.count()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embeddings.embed_documents(texts)

    def upsert(
        self,
        *,
        ids: Sequence[str],
        documents: Sequence[str],
        embeddings: Sequence[Sequence[float]],
        metadatas: Sequence[dict[str, str]],
    ) -> None:
        self._collection.upsert(
            ids=list(ids),
            documents=list(documents),
            embeddings=[list(vector) for vector in embeddings],
            metadatas=list(metadatas),
        )

    def get(
        self,
        *,
        ids: Sequence[str] | None = None,
        where: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        arguments: dict[str, Any] = {
            "include": ["documents", "metadatas"],
        }
        if ids is not None:
            arguments["ids"] = list(ids)
        if where is not None:
            arguments["where"] = where
        return self._collection.get(**arguments)

    def query(
        self,
        *,
        query: str,
        top_k: int,
        where: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        available = len(self.get(where=where).get("ids") or [])
        if available == 0:
            return {
                "ids": [[]],
                "documents": [[]],
                "metadatas": [[]],
                "distances": [[]],
            }
        arguments: dict[str, Any] = {
            "query_embeddings": [self._embeddings.embed_query(query)],
            "n_results": min(top_k, available),
            "include": ["documents", "metadatas", "distances"],
        }
        if where is not None:
            arguments["where"] = where
        return self._collection.query(**arguments)
