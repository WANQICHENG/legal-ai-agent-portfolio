"""Conservative deterministic matching for risks and verbatim citations."""

from __future__ import annotations

from dataclasses import dataclass

from app.evaluation.schemas import (
    EvalCase,
    EvidenceMatchDetail,
    EvidenceMatchKind,
    GoldEvidence,
    GoldRisk,
    RiskMatchDetail,
)
from app.schemas.evidence import ContractEvidence
from app.schemas.legal_report import LegalRiskIssue


def normalize_quote(value: str) -> str:
    """Match Citation v1 semantics by removing all Unicode whitespace only."""

    return "".join(value.split())


def match_evidence(
    actual: ContractEvidence,
    gold: GoldEvidence,
) -> EvidenceMatchKind | None:
    if actual.document_id != gold.document_id:
        return None
    if gold.page is not None and actual.page != gold.page:
        return None
    if gold.chunk_index is not None and actual.chunk_index != gold.chunk_index:
        return None
    if actual.quote == gold.quote:
        return EvidenceMatchKind.EXACT
    if normalize_quote(actual.quote) == normalize_quote(gold.quote):
        return EvidenceMatchKind.NORMALIZED
    return None


@dataclass(frozen=True, slots=True)
class _RiskCandidate:
    gold_index: int
    detail: RiskMatchDetail


def match_risks(case: EvalCase, issues: list[LegalRiskIssue]) -> list[RiskMatchDetail]:
    """Greedily consume one Gold per actual issue using stable Gold order."""

    consumed_gold: set[int] = set()
    matches: list[RiskMatchDetail] = []
    for actual_index, issue in enumerate(issues):
        candidates = [
            candidate
            for gold_index, gold in enumerate(case.expected_risks)
            if gold_index not in consumed_gold
            if (candidate := _candidate(actual_index, issue, gold_index, gold)) is not None
        ]
        if not candidates:
            continue
        selected = min(candidates, key=lambda item: (-item.detail.score, item.gold_index))
        consumed_gold.add(selected.gold_index)
        matches.append(selected.detail)
    return matches


def evidence_matches_for_issue(
    issue: LegalRiskIssue,
    gold: GoldRisk,
) -> list[EvidenceMatchDetail]:
    matches: list[EvidenceMatchDetail] = []
    for actual_index, actual in enumerate(issue.evidence):
        for gold_index, expected in enumerate(gold.expected_evidence):
            kind = match_evidence(actual, expected)
            if kind is not None:
                matches.append(
                    EvidenceMatchDetail(
                        actual_evidence_index=actual_index,
                        gold_evidence_index=gold_index,
                        kind=kind,
                        evidence=actual,
                    )
                )
                break
    return matches


def _candidate(
    actual_index: int,
    issue: LegalRiskIssue,
    gold_index: int,
    gold: GoldRisk,
) -> _RiskCandidate | None:
    risk_hits = _keyword_hits(issue.risk, gold.match_rules.risk_any_keywords)
    clause_hits = _keyword_hits(issue.clause, gold.match_rules.clause_any_keywords)
    if gold.match_rules.risk_any_keywords and not risk_hits:
        return None
    if gold.match_rules.clause_any_keywords and not clause_hits:
        return None
    evidence_matches = evidence_matches_for_issue(issue, gold)
    if not evidence_matches:
        return None

    best_evidence = min(
        evidence_matches,
        key=lambda item: (
            0 if item.kind == EvidenceMatchKind.EXACT else 1,
            item.actual_evidence_index,
            item.gold_evidence_index,
        ),
    )
    evidence_score = 100 if best_evidence.kind == EvidenceMatchKind.EXACT else 90
    score = evidence_score + len(risk_hits) * 3 + len(clause_hits) * 2
    reason = (
        f"risk_keywords={risk_hits}; clause_keywords={clause_hits}; "
        f"evidence={best_evidence.kind.value}"
    )
    return _RiskCandidate(
        gold_index=gold_index,
        detail=RiskMatchDetail(
            gold_risk_id=gold.risk_id,
            actual_issue_index=actual_index,
            matched_evidence=best_evidence,
            match_reason=reason,
            score=score,
        ),
    )


def _keyword_hits(text: str, keywords: list[str]) -> list[str]:
    haystack = normalize_quote(text).casefold()
    return [keyword for keyword in keywords if normalize_quote(keyword).casefold() in haystack]
