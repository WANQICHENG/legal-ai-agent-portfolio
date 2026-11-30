"""Chroma storage dedicated exclusively to public legal articles."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Sequence

import chromadb
from langchain_core.embeddings import Embeddings


LEGAL_COLLECTION_NAME = "legal_laws"
LEGAL_STAGING_COLLECTION_NAME = "legal_laws_staging"
LEGAL_COLLECTION_NAMES = frozenset(
    {LEGAL_COLLECTION_NAME, LEGAL_STAGING_COLLECTION_NAME}
)
DEFAULT_LEGAL_PERSIST_PATH = "./data/legal_chroma"


class LegalVectorStore:
    """Own one isolated legal collection and an injected Embeddings adapter."""

    def __init__(
        self,
        persist_path: str | Path = DEFAULT_LEGAL_PERSIST_PATH,
        *,
        embeddings: Embeddings,
        client: Any | None = None,
        collection_name: str = LEGAL_COLLECTION_NAME,
    ) -> None:
        if collection_name not in LEGAL_COLLECTION_NAMES:
            raise ValueError("unsupported legal collection name")
        self._embeddings = embeddings
        if client is None:
            path = Path(persist_path).expanduser()
            path.mkdir(parents=True, exist_ok=True)
            client = chromadb.PersistentClient(path=str(path))
        self._client = client
        self._collection_name = collection_name
        self._collection = self._client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    @property
    def collection_name(self) -> str:
        return self._collection_name

    @property
    def count(self) -> int:
        return self._collection.count()

    def sibling(self, collection_name: str) -> "LegalVectorStore":
        """Create another allowed legal collection over the same client/model."""

        return LegalVectorStore(
            embeddings=self._embeddings,
            client=self._client,
            collection_name=collection_name,
        )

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

    def clear(self) -> None:
        ids = list(self.get().get("ids") or [])
        if ids:
            self._collection.delete(ids=ids)

    def replace(
        self,
        *,
        ids: Sequence[str],
        documents: Sequence[str],
        embeddings: Sequence[Sequence[float]],
        metadatas: Sequence[dict[str, str]],
    ) -> None:
        self.clear()
        if ids:
            self.upsert(
                ids=ids,
                documents=documents,
                embeddings=embeddings,
                metadatas=metadatas,
            )

    def export(self) -> dict[str, Any]:
        """Return complete records for validated staging copy or rollback."""

        return self._collection.get(
            include=["documents", "metadatas", "embeddings"],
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
