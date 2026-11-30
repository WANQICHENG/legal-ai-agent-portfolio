"""Deterministic retrieval boundary for the isolated legal_laws collection."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .intent_mapper import map_legal_intent, profile_for_intent
from .retrieval_models import (
    LegalProvenance,
    LegalRetrievalConfig,
    LegalRetrievalQuery,
    LegalRetrievalResult,
)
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
        law_scope: tuple[str, ...] = (),
    ) -> list[LegalArticleResult]:
        normalized_query = query.strip()
        if not normalized_query:
            raise ValueError("Legal retrieval query must not be blank")
        if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k <= 0:
            raise ValueError("top_k must be a positive integer")

        where = _metadata_filter(
            category=category,
            status=status,
            law_scope=law_scope,
        )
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

    def search_legal(
        self,
        request: LegalRetrievalQuery,
        *,
        config: LegalRetrievalConfig | None = None,
    ) -> list[LegalRetrievalResult]:
        """Run scoped hybrid retrieval without changing the legacy search API."""

        resolved_config = config or LegalRetrievalConfig()
        profile = (
            profile_for_intent(request.legal_intent)
            if request.legal_intent is not None
            else map_legal_intent(
                request.query_text,
                risk_category=request.risk_category,
            )
        )
        where = _legal_metadata_filter(
            categories=profile.categories,
            status=resolved_config.default_status,
            law_scope=request.law_scope,
        )
        raw = self._vector_store.query(
            query=request.query_text,
            top_k=request.top_k * resolved_config.candidate_multiplier,
            where=where,
        )
        candidates = [
            _result(article_id, content, metadata or {}, distance)
            for article_id, content, metadata, distance in zip(
                (raw.get("ids") or [[]])[0],
                (raw.get("documents") or [[]])[0],
                (raw.get("metadatas") or [[]])[0],
                (raw.get("distances") or [[]])[0],
                strict=True,
            )
        ]
        from .legal_ranker import rank_legal_articles

        ranked = rank_legal_articles(
            candidates,
            query_text=request.query_text,
            profile=profile,
            config=resolved_config,
            law_scope=request.law_scope,
            effective_date=request.effective_date,
        )
        return [
            _retrieval_result(item.result, item.final_score)
            for item in ranked[: request.top_k]
        ]


def _metadata_filter(
    *,
    category: str | None,
    status: str | None,
    law_scope: tuple[str, ...] = (),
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
    if any(not isinstance(value, str) or not value.strip() for value in law_scope):
        raise ValueError("law_scope must contain non-blank law names")
    normalized_laws = tuple(value.strip() for value in law_scope)
    if len(normalized_laws) != len(set(normalized_laws)):
        raise ValueError("law_scope must not contain duplicates")
    if normalized_laws:
        filters.append({"law_name": {"$in": list(normalized_laws)}})
    if not filters:
        return None
    if len(filters) == 1:
        return filters[0]
    return {"$and": filters}


def _legal_metadata_filter(
    *,
    categories: tuple[str, ...],
    status: str,
    law_scope: tuple[str, ...],
) -> dict[str, Any]:
    filters: list[dict[str, Any]] = [{"status": status}]
    if categories:
        filters.append({"category": {"$in": list(categories)}})
    if law_scope:
        filters.append({"law_name": {"$in": list(law_scope)}})
    return filters[0] if len(filters) == 1 else {"$and": filters}


def _retrieval_result(
    candidate: LegalArticleResult,
    final_score: float,
) -> LegalRetrievalResult:
    metadata = candidate.metadata
    required = (
        "article_id",
        "document_id",
        "version",
        "content_hash",
        "source_url",
    )
    missing = [field for field in required if not metadata.get(field)]
    if missing:
        raise ValueError(
            "legal retrieval result lacks required provenance metadata: "
            + ", ".join(missing)
        )
    provenance = LegalProvenance(
        article_id=metadata["article_id"],
        document_id=metadata["document_id"],
        version=metadata["version"],
        content_hash=metadata["content_hash"],
        source_url=metadata["source_url"],
    )
    return LegalRetrievalResult(
        article_id=candidate.article_id,
        document_id=metadata["document_id"],
        score=final_score,
        metadata=dict(metadata),
        provenance=provenance,
    )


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
