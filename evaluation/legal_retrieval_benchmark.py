"""Deterministic retrieval metrics for the P2.6 legal-agent benchmark."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence


@dataclass(frozen=True, slots=True)
class LegalRetrievalMetrics:
    article_recall_at_k: float
    authority_recall: float
    precision: float
    wrong_authority_rate: float

    def to_dict(self) -> dict[str, float]:
        return {
            "article_recall_at_k": self.article_recall_at_k,
            "authority_recall": self.authority_recall,
            "precision": self.precision,
            "wrong_authority_rate": self.wrong_authority_rate,
        }


def score_legal_retrieval(
    expected_authorities: Sequence[Mapping[str, Any]],
    retrieved_articles: Sequence[Mapping[str, Any]],
    *,
    top_k: int,
) -> LegalRetrievalMetrics:
    """Score exact authority/article alignment without semantic judging."""

    expected_pairs = _authority_pairs(expected_authorities)
    expected_laws = {law for law, _ in expected_pairs}
    returned = tuple(retrieved_articles[:top_k])
    returned_pairs = {
        (_text(item, "law_name"), _text(item, "article_number"))
        for item in returned
        if _text(item, "law_name") and _text(item, "article_number")
    }
    returned_laws = {law for law, _ in returned_pairs}
    correct = returned_pairs & expected_pairs
    wrong_laws = returned_laws - expected_laws
    return LegalRetrievalMetrics(
        article_recall_at_k=_ratio(len(correct), len(expected_pairs)),
        authority_recall=_ratio(
            len(returned_laws & expected_laws), len(expected_laws)
        ),
        precision=_ratio(len(correct), len(returned_pairs)),
        wrong_authority_rate=_ratio(len(wrong_laws), len(returned_laws)),
    )


def _authority_pairs(
    authorities: Sequence[Mapping[str, Any]],
) -> set[tuple[str, str]]:
    pairs: set[tuple[str, str]] = set()
    for authority in authorities:
        law_name = _text(authority, "law_name")
        numbers = authority.get("article_numbers")
        if not law_name or not isinstance(numbers, list):
            continue
        pairs.update(
            (law_name, number.strip())
            for number in numbers
            if isinstance(number, str) and number.strip()
        )
    return pairs


def _text(value: Mapping[str, Any], field: str) -> str:
    candidate = value.get(field)
    return candidate.strip() if isinstance(candidate, str) else ""


def _ratio(numerator: int, denominator: int) -> float:
    return numerator / denominator if denominator else 0.0
