"""Fail-closed mapping from verified Agent Core output to the public report."""

from __future__ import annotations

from app.agent_core.errors import AgentReportAdapterError
from app.agent_core.schemas import VerifiedAgentResult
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
        recommendations: list[str] = []
        for verified in result.issues:
            evidence = _validated_evidence(
                verified.evidence,
                expected_document_id=document_id,
            )
            issues.append(
                LegalRiskIssue(
                    clause=verified.clause,
                    risk=verified.risk,
                    severity=verified.severity,
                    evidence=evidence,
                    suggestion=verified.suggestion,
                )
            )
            cited_evidence.extend(evidence)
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
            sources=build_sources(cited_evidence),
        )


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
