"""Deterministic grounding and cross-run consistency metrics."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from typing import Any, Mapping, Sequence


SUPPORTED_REQUIREMENTS = frozenset(
    {"risk", "contract_evidence", "legal_basis", "recommendation"}
)


@dataclass(frozen=True, slots=True)
class LegalReasoningMetrics:
    grounding_score: float
    unsupported_claim_rate: float

    def to_dict(self) -> dict[str, float]:
        return {
            "grounding_score": self.grounding_score,
            "unsupported_claim_rate": self.unsupported_claim_rate,
        }


def score_legal_reasoning(
    issues: Sequence[Mapping[str, Any]],
    expected_requirements: Sequence[str],
    forbidden_claims: Sequence[str],
    knowledge_articles: Mapping[str, Mapping[str, Any]],
) -> LegalReasoningMetrics:
    requirements = tuple(
        item for item in expected_requirements if item in SUPPORTED_REQUIREMENTS
    )
    requirement_scores = [
        _requirement_met(requirement, issues) for requirement in requirements
    ]
    unsupported = sum(
        _issue_is_unsupported(issue, forbidden_claims, knowledge_articles)
        for issue in issues
    )
    return LegalReasoningMetrics(
        grounding_score=_average(requirement_scores),
        unsupported_claim_rate=_ratio(unsupported, len(issues)),
    )


def authority_set_similarity(
    runs: Sequence[Sequence[Mapping[str, Any]]],
) -> float:
    """Average pairwise Jaccard similarity for exactly three observed runs."""

    if len(runs) != 3:
        return 0.0
    sets = [_authority_set(run) for run in runs]
    scores = []
    for left, right in combinations(sets, 2):
        union = left | right
        scores.append(len(left & right) / len(union) if union else 1.0)
    return _average(scores)


def _requirement_met(
    requirement: str, issues: Sequence[Mapping[str, Any]]
) -> float:
    if requirement == "risk":
        return float(any(_text(issue, "risk") for issue in issues))
    if requirement == "contract_evidence":
        return float(any(_contract_evidence(issue) for issue in issues))
    if requirement == "legal_basis":
        return float(any(_legal_citations(issue) for issue in issues))
    if requirement == "recommendation":
        return float(any(_text(issue, "suggestion") for issue in issues))
    return 0.0


def _issue_is_unsupported(
    issue: Mapping[str, Any],
    forbidden_claims: Sequence[str],
    knowledge_articles: Mapping[str, Mapping[str, Any]],
) -> int:
    issue_text = " ".join(
        _text(issue, field).casefold() for field in ("risk", "suggestion")
    )
    if any(claim.casefold() in issue_text for claim in forbidden_claims):
        return 1
    citations = _legal_citations(issue)
    if issue.get("legal_claim") is True and not citations:
        return 1
    return int(
        any(
            _text(citation, "article_id") not in knowledge_articles
            for citation in citations
        )
    )


def _contract_evidence(issue: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    value = issue.get("evidence")
    if not isinstance(value, list):
        return []
    return [
        item
        for item in value
        if isinstance(item, Mapping)
        and isinstance(item.get("page"), int)
        and isinstance(item.get("quote"), str)
        and bool(item["quote"].strip())
    ]


def _legal_citations(issue: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    value = issue.get("legal_citations")
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, Mapping)]


def _authority_set(
    citations: Sequence[Mapping[str, Any]],
) -> set[tuple[str, str]]:
    return {
        (_text(item, "law_name"), _text(item, "article_number"))
        for item in citations
        if _text(item, "law_name") and _text(item, "article_number")
    }


def _text(value: Mapping[str, Any], field: str) -> str:
    candidate = value.get(field)
    return candidate.strip() if isinstance(candidate, str) else ""


def _average(values: Sequence[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _ratio(numerator: int, denominator: int) -> float:
    return numerator / denominator if denominator else 0.0
