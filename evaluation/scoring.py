"""Deterministic Phase N1 scores; no LLM judge or fuzzy matching."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from .models import EvaluationCase


CATEGORY_TERMS: dict[str, tuple[str, ...]] = {
    "payment": ("payment", "付款", "支付"),
    "renewal": ("renewal", "自动续约", "自动续期", "续约", "续期"),
    "breach": ("breach", "违约责任", "违约"),
}


@dataclass(frozen=True)
class CaseScores:
    risk_score: int
    citation_score: int
    structure_score: int


def _issues(report: Mapping[str, Any]) -> list[dict[str, Any]]:
    value = report.get("issues")
    if not isinstance(value, list):
        return []
    return [issue for issue in value if isinstance(issue, dict)]


def _issue_text(issue: Mapping[str, Any]) -> str:
    fields = (
        issue.get("category"),
        issue.get("risk_category"),
        issue.get("clause"),
        issue.get("risk"),
    )
    return " ".join(value.casefold() for value in fields if isinstance(value, str))


def score_risk_detection(case: EvaluationCase, report: Mapping[str, Any]) -> int:
    issue_texts = [_issue_text(issue) for issue in _issues(report)]
    for category in case.expected.risk_categories:
        normalized = category.casefold()
        terms = CATEGORY_TERMS.get(normalized, (normalized,))
        if not any(any(term.casefold() in text for term in terms) for text in issue_texts):
            return 0
    return 1


def _valid_evidence(report: Mapping[str, Any]) -> list[dict[str, Any]]:
    valid: list[dict[str, Any]] = []
    for issue in _issues(report):
        evidence_items = issue.get("evidence")
        if not isinstance(evidence_items, list):
            continue
        for evidence in evidence_items:
            if not isinstance(evidence, dict):
                continue
            page = evidence.get("page")
            quote = evidence.get("quote")
            document_id = evidence.get("document_id")
            if (
                isinstance(page, int)
                and not isinstance(page, bool)
                and page > 0
                and isinstance(quote, str)
                and bool(quote.strip())
                and isinstance(document_id, str)
                and bool(document_id.strip())
            ):
                valid.append(evidence)
    return valid


def score_citation(case: EvaluationCase, report: Mapping[str, Any]) -> int:
    evidence = _valid_evidence(report)
    if not evidence:
        return 0
    expected_pages = set(case.expected.expected_pages)
    if not expected_pages:
        return 1
    actual_pages = {item["page"] for item in evidence}
    return int(expected_pages.issubset(actual_pages))


def score_structure(report: Mapping[str, Any]) -> int:
    risk_level = report.get("risk_level")
    raw_issues = report.get("issues")
    if not isinstance(risk_level, str) or not risk_level.strip():
        return 0
    if not isinstance(raw_issues, list) or not raw_issues:
        return 0
    for issue in raw_issues:
        if not isinstance(issue, dict) or not isinstance(issue.get("evidence"), list):
            return 0
    return 1


def score_evidence_page_match(
    expected_pages: Sequence[int], report: Mapping[str, Any]
) -> int:
    """Return 1 only when every expected page has valid cited evidence."""

    if not expected_pages:
        return 0
    actual_pages = {evidence["page"] for evidence in _valid_evidence(report)}
    return int(set(expected_pages).issubset(actual_pages))


def score_evidence_keyword_match(
    expected_keywords: Sequence[str], report: Mapping[str, Any]
) -> int:
    """Match every keyword exactly against risk text or evidence quotes."""

    keywords = [
        keyword.strip().casefold()
        for keyword in expected_keywords
        if isinstance(keyword, str) and keyword.strip()
    ]
    if not keywords:
        return 0

    searchable_parts: list[str] = []
    for issue in _issues(report):
        risk = issue.get("risk")
        if isinstance(risk, str):
            searchable_parts.append(risk)
        evidence_items = issue.get("evidence")
        if not isinstance(evidence_items, list):
            continue
        for evidence in evidence_items:
            if isinstance(evidence, Mapping):
                quote = evidence.get("quote")
                if isinstance(quote, str):
                    searchable_parts.append(quote)

    searchable_text = "\n".join(searchable_parts).casefold()
    return int(all(keyword in searchable_text for keyword in keywords))


def score_case(case: EvaluationCase, report: Mapping[str, Any]) -> CaseScores:
    return CaseScores(
        risk_score=score_risk_detection(case, report),
        citation_score=score_citation(case, report),
        structure_score=score_structure(report),
    )
