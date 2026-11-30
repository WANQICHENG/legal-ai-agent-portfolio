"""Pure arithmetic for per-run micro and macro evaluation metrics."""

from __future__ import annotations

from collections.abc import Iterable
from statistics import mean

from app.evaluation.schemas import (
    AggregateMetrics,
    EvalCaseResult,
    MacroMetrics,
)


def safe_ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def aggregate_micro(results: list[EvalCaseResult]) -> AggregateMetrics:
    gold = sum(result.gold_risk_count for result in results)
    actual = sum(result.actual_risk_count for result in results)
    matched = sum(result.matched_risk_count for result in results)
    actual_issues_with_citation = sum(
        result.actual_issue_with_citation_count for result in results
    )
    gold_aligned_issues = sum(
        result.gold_aligned_issue_count for result in results
    )
    citations = sum(result.citation_count for result in results)
    gold_aligned_citations = sum(
        result.gold_aligned_citation_count for result in results
    )
    integrity_valid = sum(
        result.citation_integrity_valid_count for result in results
    )
    unsupported = sum(result.unsupported_issue_count for result in results)
    return AggregateMetrics(
        case_count=len(results),
        gold_risk_count=gold,
        actual_risk_count=actual,
        matched_risk_count=matched,
        risk_recall=safe_ratio(matched, gold),
        actual_issue_with_citation_count=actual_issues_with_citation,
        gold_aligned_issue_count=gold_aligned_issues,
        gold_citation_accuracy=safe_ratio(
            gold_aligned_issues, actual_issues_with_citation
        ),
        citation_count=citations,
        gold_aligned_citation_count=gold_aligned_citations,
        gold_citation_precision=safe_ratio(gold_aligned_citations, citations),
        citation_integrity_valid_count=integrity_valid,
        citation_integrity_precision=safe_ratio(integrity_valid, citations),
        unsupported_issue_count=unsupported,
        unsupported_claim_rate=safe_ratio(unsupported, actual),
        known_hallucination_count=sum(
            result.known_hallucination_count for result in results
        ),
    )


def aggregate_macro(results: list[EvalCaseResult]) -> MacroMetrics:
    return MacroMetrics(
        risk_recall=_mean_defined(result.risk_recall for result in results),
        gold_citation_accuracy=_mean_defined(
            result.gold_citation_accuracy for result in results
        ),
        gold_citation_precision=_mean_defined(
            result.gold_citation_precision for result in results
        ),
        citation_integrity_precision=_mean_defined(
            result.citation_integrity_precision for result in results
        ),
        unsupported_claim_rate=_mean_defined(
            result.unsupported_claim_rate for result in results
        ),
    )


def _mean_defined(values: Iterable[float | None]) -> float | None:
    defined = [value for value in values if value is not None]
    return mean(defined) if defined else None
