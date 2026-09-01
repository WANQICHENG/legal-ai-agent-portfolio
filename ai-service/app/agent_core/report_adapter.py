"""Fail-closed mapping from verified Agent Core output to the public report."""

from __future__ import annotations

from app.agent_core.citation_builder import build_legal_citation_sources
from app.agent_core.citation_validator import (
    LegalCitationValidationError,
    validate_legal_citations,
)
from app.agent_core.errors import AgentReportAdapterError
from app.agent_core.schemas import (
    LegalCitation,
    LegalEvidenceEntry,
    VerifiedAgentResult,
    VerifiedRiskIssue,
)
from app.schemas.evidence import ContractEvidence
from app.schemas.legal_report import LegalRiskIssue, LegalRiskReport, RiskLevel
from app.skill.evidence_binding import build_sources

RISK_PRIORITY: dict[RiskLevel, int] = {
    "unknown": 0,
    "low": 1,
    "medium": 2,
    "high": 3,
    "critical": 4,
}


class AgentReportAdapter:
    def from_verified(
        self,
        result: VerifiedAgentResult,
        *,
        expected_document_id: str,
    ) -> LegalRiskReport:
        document_id = expected_document_id.strip()
        if not document_id:
            raise AgentReportAdapterError("expected document scope is required")
        if not result.issues:
            return _empty_verified_report()

        issues: list[LegalRiskIssue] = []
        cited_evidence: list[ContractEvidence] = []
        cited_legal_citations: list[LegalCitation] = []
        recommendations: list[str] = []
        for verified in result.issues:
            evidence = _validated_evidence(
                verified.evidence,
                expected_document_id=document_id,
            )
            legal_citations = _validated_legal_citations(verified)
            issues.append(
                LegalRiskIssue(
                    clause=verified.clause,
                    risk=verified.risk,
                    severity=verified.severity,
                    evidence=evidence,
                    suggestion=verified.suggestion,
                    risk_category=verified.risk_category,
                    requires_legal_evidence=verified.requires_legal_evidence,
                    legal_citation_ids=[
                        citation.citation_id for citation in legal_citations
                    ],
                )
            )
            cited_evidence.extend(evidence)
            cited_legal_citations.extend(legal_citations)
            if verified.suggestion not in recommendations:
                recommendations.append(verified.suggestion)

        summary = result.summary.strip() or f"识别到 {len(issues)} 项经证据验证的合同风险。"
        return LegalRiskReport(
            summary=summary,
            risk_level=max(
                (issue.severity for issue in issues),
                key=RISK_PRIORITY.__getitem__,
            ),
            issues=issues,
            recommendations=recommendations,
            sources=[
                *[
                    {"type": "contract", **source}
                    for source in build_sources(cited_evidence)
                ],
                *build_legal_citation_sources(cited_legal_citations),
            ],
        )


def _validated_legal_citations(
    issue: VerifiedRiskIssue,
) -> list[LegalCitation]:
    binding = issue.evidence_binding
    if binding.contract_citations and binding.contract_citations != issue.evidence_ids:
        raise AgentReportAdapterError(
            "contract evidence binding does not match verified evidence"
        )

    if not issue.legal_evidence and not issue.legal_citations:
        if binding.legal_citations:
            raise AgentReportAdapterError(
                "legal evidence binding has no trusted evidence"
            )
        return []

    if (
        len(binding.legal_citations) != len(issue.legal_evidence)
        or len(issue.legal_citations) != len(issue.legal_evidence)
    ):
        raise AgentReportAdapterError("legal citation binding is incomplete")

    entries = [
        LegalEvidenceEntry(evidence_id=evidence_id, evidence=evidence)
        for evidence_id, evidence in zip(
            binding.legal_citations,
            issue.legal_evidence,
            strict=True,
        )
    ]
    if [citation.evidence_id for citation in issue.legal_citations] != (
        binding.legal_citations
    ):
        raise AgentReportAdapterError(
            "legal citation IDs do not match evidence binding"
        )
    try:
        validate_legal_citations(issue.legal_citations, entries)
    except LegalCitationValidationError as exc:
        raise AgentReportAdapterError("legal citation validation failed") from exc
    return list(issue.legal_citations)


def _validated_evidence(
    evidence: list[ContractEvidence],
    *,
    expected_document_id: str,
) -> list[ContractEvidence]:
    if not evidence:
        raise AgentReportAdapterError("verified issue has no contract evidence")

    validated: list[ContractEvidence] = []
    seen: set[tuple[str, str, int | None, int, str]] = set()
    for item in evidence:
        if item.document_id != expected_document_id:
            raise AgentReportAdapterError("verified evidence is outside document scope")
        if not item.filename.strip() or not item.quote.strip():
            raise AgentReportAdapterError("verified evidence metadata is incomplete")
        if item.page is not None and item.page <= 0:
            raise AgentReportAdapterError("verified evidence page is invalid")
        if item.chunk_index < 0:
            raise AgentReportAdapterError("verified evidence chunk index is invalid")
        identity = (
            item.document_id,
            item.filename,
            item.page,
            item.chunk_index,
            item.quote,
        )
        if identity in seen:
            continue
        seen.add(identity)
        validated.append(item)
    if not validated:
        raise AgentReportAdapterError("verified issue has no unique contract evidence")
    return validated


def _empty_verified_report() -> LegalRiskReport:
    return LegalRiskReport(
        summary=(
            "当前证据范围内未发现经验证支持的合同风险；"
            "这不代表合同不存在其他风险。"
        ),
        risk_level="unknown",
        issues=[],
        recommendations=["建议由专业律师结合完整合同及交易背景进一步复核。"],
        sources=[],
    )
