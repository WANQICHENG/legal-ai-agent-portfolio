"""Deterministic hybrid ranking for trusted legal vector candidates."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import re
from typing import Sequence

from .intent_mapper import LegalIntentProfile
from .retrieval_models import LegalRetrievalConfig
from .retriever import LegalArticleResult


@dataclass(frozen=True, slots=True)
class RankedLegalArticle:
    result: LegalArticleResult
    final_score: float
    semantic_score: float
    keyword_score: float
    metadata_score: float


def rank_legal_articles(
    candidates: Sequence[LegalArticleResult],
    *,
    query_text: str,
    profile: LegalIntentProfile,
    config: LegalRetrievalConfig,
    law_scope: tuple[str, ...] = (),
    effective_date: str | None = None,
) -> list[RankedLegalArticle]:
    ranked = [
        _rank_candidate(
            candidate,
            query_text=query_text,
            profile=profile,
            config=config,
            law_scope=law_scope,
            effective_date=effective_date,
        )
        for candidate in candidates
        if _eligible(candidate, law_scope=law_scope, effective_date=effective_date)
    ]
    return sorted(
        ranked,
        key=lambda item: (
            item.final_score,
            item.result.metadata.get("status") == "active",
            item.result.metadata.get("category") in profile.categories,
            _exact_article_match(query_text, item.result),
            item.semantic_score,
            _authoritative(item.result, config),
            item.result.article_id,
        ),
        reverse=True,
    )


def _rank_candidate(
    candidate: LegalArticleResult,
    *,
    query_text: str,
    profile: LegalIntentProfile,
    config: LegalRetrievalConfig,
    law_scope: tuple[str, ...],
    effective_date: str | None,
) -> RankedLegalArticle:
    semantic = max(0.0, min(1.0, (candidate.score + 1.0) / 2.0))
    searchable = " ".join(
        (
            candidate.content,
            candidate.law_name,
            candidate.article_number,
        )
    ).casefold()
    matched = sum(
        1 for keyword in profile.keywords if keyword.casefold() in searchable
    )
    profile_keyword = matched / len(profile.keywords)
    keyword = max(profile_keyword, _query_overlap(query_text, searchable))
    if _exact_article_match(query_text, candidate):
        keyword = 1.0

    metadata_parts = (
        float(candidate.metadata.get("status") == "active"),
        float(candidate.metadata.get("category") in profile.categories),
        float(
            candidate.law_name
            in (law_scope or profile.preferred_laws)
        ),
        float(_effective_on(candidate, effective_date)),
        float(_authoritative(candidate, config)),
    )
    metadata = sum(metadata_parts) / len(metadata_parts)
    final = (
        config.semantic_weight * semantic
        + config.keyword_weight * keyword
        + config.metadata_weight * metadata
    )
    return RankedLegalArticle(
        result=candidate,
        final_score=round(final, 12),
        semantic_score=semantic,
        keyword_score=keyword,
        metadata_score=metadata,
    )


def _eligible(
    candidate: LegalArticleResult,
    *,
    law_scope: tuple[str, ...],
    effective_date: str | None,
) -> bool:
    if candidate.metadata.get("status") != "active":
        return False
    if law_scope and candidate.law_name not in law_scope:
        return False
    return _effective_on(candidate, effective_date)


def _effective_on(
    candidate: LegalArticleResult,
    effective_date: str | None,
) -> bool:
    if effective_date is None:
        return True
    value = candidate.metadata.get("effective_date")
    try:
        return bool(value) and date.fromisoformat(value) <= date.fromisoformat(
            effective_date
        )
    except ValueError:
        return False


def _exact_article_match(
    query_text: str,
    candidate: LegalArticleResult,
) -> bool:
    article_number = candidate.article_number.strip().casefold()
    return bool(article_number) and article_number in query_text.casefold()


def _query_overlap(query_text: str, searchable: str) -> float:
    normalized = re.sub(
        r"[^0-9A-Za-z\u4e00-\u9fff]+", "", query_text
    ).casefold()
    if not normalized:
        return 0.0
    units = {
        normalized[index : index + size]
        for size in (2, 3, 4)
        for index in range(max(0, len(normalized) - size + 1))
    }
    if not units:
        return float(normalized in searchable)
    return sum(unit in searchable for unit in units) / len(units)


def _authoritative(
    candidate: LegalArticleResult,
    config: LegalRetrievalConfig,
) -> bool:
    source_url = candidate.metadata.get("source_url", "").casefold()
    return any(marker.casefold() in source_url for marker in config.source_authority_markers)
