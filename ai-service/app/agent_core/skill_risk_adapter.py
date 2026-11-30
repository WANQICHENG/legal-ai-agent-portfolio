"""Fail-closed adapter from deterministic Skill results to internal risks."""

from __future__ import annotations

from app.agent_core.citation_builder import build_legal_citations
from app.agent_core.errors import AgentSkillIntegrationError
from app.agent_core.schemas import (
    EvidenceEntry,
    LegalEvidenceEntry,
    RiskEvidenceBinding,
    VerifiedRiskIssue,
)
from legal_skills.models import SkillResult


class SkillRiskEvaluationAdapter:
    """Bind Skill risk signals only to evidence already owned by Agent State."""

    def adapt(
        self,
        result: SkillResult,
        *,
        contract_evidence: list[EvidenceEntry],
        legal_evidence: list[LegalEvidenceEntry],
        expected_document_id: str,
    ) -> list[VerifiedRiskIssue]:
        contract_map = {entry.evidence_id: entry for entry in contract_evidence}
        legal_map = {entry.evidence_id: entry for entry in legal_evidence}
        issues: list[VerifiedRiskIssue] = []

        for index, risk_item in enumerate(result.risk_items, start=1):
            contract_ids = [
                evidence_id
                for evidence_id in risk_item.evidence_ids
                if evidence_id.startswith("E")
            ]
            legal_ids = [
                evidence_id
                for evidence_id in risk_item.evidence_ids
                if evidence_id.startswith("L")
            ]
            if len(contract_ids) + len(legal_ids) != len(risk_item.evidence_ids):
                raise AgentSkillIntegrationError(
                    "skill result contains an invalid evidence identifier"
                )
            unknown_ids = [
                evidence_id
                for evidence_id in contract_ids
                if evidence_id not in contract_map
            ] + [
                evidence_id
                for evidence_id in legal_ids
                if evidence_id not in legal_map
            ]
            if unknown_ids:
                raise AgentSkillIntegrationError(
                    "skill result references evidence outside Agent State"
                )
            if not contract_ids and not legal_ids:
                raise AgentSkillIntegrationError(
                    "skill risk requires contract or legal evidence"
                )

            trusted_contract = [contract_map[value] for value in contract_ids]
            if any(
                entry.evidence.document_id != expected_document_id
                or not entry.evidence.filename.strip()
                or not entry.evidence.quote.strip()
                or (entry.evidence.page is not None and entry.evidence.page <= 0)
                or entry.evidence.chunk_index < 0
                for entry in trusted_contract
            ):
                raise AgentSkillIntegrationError(
                    "skill contract evidence failed trusted scope validation"
                )

            trusted_legal = [legal_map[value] for value in legal_ids]
            legal_citations = build_legal_citations(trusted_legal)
            issues.append(
                VerifiedRiskIssue(
                    candidate_id=f"S{index}",
                    clause=risk_item.risk_category,
                    risk=risk_item.description,
                    severity="unknown",
                    evidence_ids=contract_ids,
                    evidence=[entry.evidence for entry in trusted_contract],
                    legal_evidence=[entry.evidence for entry in trusted_legal],
                    legal_citations=legal_citations,
                    evidence_binding=RiskEvidenceBinding(
                        contract_citations=contract_ids,
                        legal_citations=legal_ids,
                    ),
                    suggestion="建议结合已绑定证据进行专业复核。",
                    risk_category=risk_item.risk_category,
                    requires_legal_evidence=bool(legal_ids),
                )
            )
        return issues
