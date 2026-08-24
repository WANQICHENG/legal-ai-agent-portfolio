"""Deterministic retrieval boundary for the isolated legal_laws collection."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .schema import LEGAL_ARTICLE_STATUSES
from .vector_store import LegalVectorStore


@dataclass(frozen=True, slots=True)
class LegalArticleResult:
    article_id: str
    law_name: str
    article_number: str
    content: str
    score: float
    metadata: dict[str, str]


class LegalRetriever:
    def __init__(self, vector_store: LegalVectorStore) -> None:
        self._vector_store = vector_store

    def search(
        self,
        query: str,
        top_k: int = 5,
        *,
        category: str | None = None,
        status: str | None = None,
    ) -> list[LegalArticleResult]:
        normalized_query = query.strip()
        if not normalized_query:
            raise ValueError("Legal retrieval query must not be blank")
        if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k <= 0:
            raise ValueError("top_k must be a positive integer")

        where = _metadata_filter(category=category, status=status)
        raw = self._vector_store.query(
            query=normalized_query,
            top_k=top_k,
            where=where,
        )
        ids = (raw.get("ids") or [[]])[0]
        documents = (raw.get("documents") or [[]])[0]
        metadatas = (raw.get("metadatas") or [[]])[0]
        distances = (raw.get("distances") or [[]])[0]
        return [
            _result(article_id, content, metadata or {}, distance)
            for article_id, content, metadata, distance in zip(
                ids,
                documents,
                metadatas,
                distances,
                strict=True,
            )
        ]


def _metadata_filter(
    *,
    category: str | None,
    status: str | None,
) -> dict[str, Any] | None:
    filters = []
    for field, value in (("category", category), ("status", status)):
        if value is None:
            continue
        normalized = value.strip()
        if not normalized:
            raise ValueError(f"{field} filter must not be blank")
        if field == "status" and normalized not in LEGAL_ARTICLE_STATUSES:
            raise ValueError("status filter is invalid")
        filters.append({field: normalized})
    if not filters:
        return None
    if len(filters) == 1:
        return filters[0]
    return {"$and": filters}


def _result(
    article_id: str,
    content: str,
    metadata: dict[str, Any],
    distance: float,
) -> LegalArticleResult:
    normalized_metadata = {
        str(key): str(value)
        for key, value in metadata.items()
        if value is not None
    }
    return LegalArticleResult(
        article_id=str(metadata.get("article_id") or article_id),
        law_name=str(metadata.get("law_name") or ""),
        article_number=str(metadata.get("article_number") or ""),
        content=str(content),
        score=max(-1.0, min(1.0, 1.0 - float(distance))),
        metadata=normalized_metadata,
    )
