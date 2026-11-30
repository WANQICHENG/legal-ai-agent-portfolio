"""Offline evaluator accepting only human Gold and a public LegalRiskReport."""

from __future__ import annotations

from app.evaluation.integrity import citation_integrity_reasons
from app.evaluation.matcher import evidence_matches_for_issue, match_risks, normalize_quote
from app.evaluation.metrics import safe_ratio
from app.evaluation.schemas import CitationIntegrityFailure, EvalCase, EvalCaseResult
from app.schemas.legal_report import LegalRiskReport


class AgentEvaluator:
    def evaluate(
        self,
        case: EvalCase,
        report: LegalRiskReport,
        *,
        latency_ms: float = 0,
        retry_count: int | None = None,
        tool_call_count: int | None = None,
    ) -> EvalCaseResult:
        matches = match_risks(case, report.issues)
        matched_by_actual = {match.actual_issue_index: match for match in matches}
        gold_by_id = {risk.risk_id: risk for risk in case.expected_risks}

        actual_issue_with_citation_count = sum(
            bool(issue.evidence) for issue in report.issues
        )
        citation_count = sum(len(issue.evidence) for issue in report.issues)
        gold_aligned_issue_count = 0
        gold_aligned_citation_count = 0
        citation_integrity_valid_count = 0
        citation_integrity_failures: list[CitationIntegrityFailure] = []
        for actual_index, issue in enumerate(report.issues):
            for evidence_index, evidence in enumerate(issue.evidence):
                reasons = citation_integrity_reasons(case, evidence)
                if reasons:
                    citation_integrity_failures.append(
                        CitationIntegrityFailure(
                            actual_issue_index=actual_index,
                            actual_evidence_index=evidence_index,
                            reasons=reasons,
                        )
                    )
                else:
                    citation_integrity_valid_count += 1

            match = matched_by_actual.get(actual_index)
            if match is None:
                continue
            gold = gold_by_id[match.gold_risk_id]
            evidence_matches = evidence_matches_for_issue(issue, gold)
            correct_actual_indexes = {
                evidence.actual_evidence_index for evidence in evidence_matches
            }
            gold_aligned_citation_count += len(correct_actual_indexes)
            in_scope = all(
                evidence.document_id == case.document.document_id
                for evidence in issue.evidence
            )
            if correct_actual_indexes and in_scope:
                gold_aligned_issue_count += 1

        matched_gold_ids = {match.gold_risk_id for match in matches}
        matched_actual_indexes = {match.actual_issue_index for match in matches}
        unsupported = [
            index for index in range(len(report.issues)) if index not in matched_actual_indexes
        ]
        hallucinations = [
            index
            for index, issue in enumerate(report.issues)
            if _contains_forbidden_claim(issue.clause, issue.risk, issue.suggestion, case.forbidden_claims)
        ]
        gold_count = len(case.expected_risks)
        actual_count = len(report.issues)
        return EvalCaseResult(
            case_id=case.case_id,
            actual_report=report,
            gold_risk_count=gold_count,
            actual_risk_count=actual_count,
            matched_risk_count=len(matches),
            risk_recall=safe_ratio(len(matches), gold_count),
            actual_issue_with_citation_count=actual_issue_with_citation_count,
            gold_aligned_issue_count=gold_aligned_issue_count,
            gold_citation_accuracy=safe_ratio(
                gold_aligned_issue_count, actual_issue_with_citation_count
            ),
            citation_count=citation_count,
            gold_aligned_citation_count=gold_aligned_citation_count,
            gold_citation_precision=safe_ratio(
                gold_aligned_citation_count, citation_count
            ),
            citation_integrity_valid_count=citation_integrity_valid_count,
            citation_integrity_precision=safe_ratio(citation_integrity_valid_count, citation_count),
            citation_integrity_failures=citation_integrity_failures,
            unsupported_issue_count=len(unsupported),
            unsupported_claim_rate=safe_ratio(len(unsupported), actual_count),
            known_hallucination_count=len(hallucinations),
            latency_ms=latency_ms,
            retry_count=retry_count,
            tool_call_count=tool_call_count,
            matches=matches,
            missed_gold_risks=[
                risk.risk_id
                for risk in case.expected_risks
                if risk.risk_id not in matched_gold_ids
            ],
            unsupported_actual_issues=unsupported,
            known_hallucination_issues=hallucinations,
        )


def _contains_forbidden_claim(
    clause: str,
    risk: str,
    suggestion: str,
    forbidden_claims: list[str],
) -> bool:
    actual_text = normalize_quote(" ".join((clause, risk, suggestion))).casefold()
    return any(
        normalize_quote(claim).casefold() in actual_text for claim in forbidden_claims
    )
