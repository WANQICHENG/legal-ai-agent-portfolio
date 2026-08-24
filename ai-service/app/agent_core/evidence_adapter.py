"""Internal adapters that keep contract and legal evidence explicitly typed."""

from __future__ import annotations

from typing import Any

from app.agent_core.schemas import (
    ContractEvidenceContext,
    EvidenceEntry,
    LegalEvidenceContext,
    LegalEvidenceEntry,
    UnifiedEvidence,
)
from app.agent_core.state import AgentState
from app.agent_core.tracing import NodeTrace, elapsed_ms, trace_started


def merge_evidence(
    contract_evidence: list[EvidenceEntry],
    legal_evidence: list[LegalEvidenceEntry],
) -> list[UnifiedEvidence]:
    merged: list[UnifiedEvidence] = [
        ContractEvidenceContext(
            evidence_id=entry.evidence_id,
            page=entry.evidence.page,
            quote=entry.evidence.quote,
        )
        for entry in contract_evidence
    ]
    merged.extend(
        LegalEvidenceContext(
            evidence_id=entry.evidence_id,
            law_name=entry.evidence.law_name,
            article_number=entry.evidence.article_number,
            content=entry.evidence.content,
            status=entry.evidence.status,
        )
        for entry in legal_evidence
    )
    return merged


class EvidenceMergeNode:
    async def merge(self, state: AgentState) -> dict[str, Any]:
        started_at = trace_started()
        contract_evidence = list(state["evidence_pool"])
        legal_evidence = list(state["legal_evidence"])
        merged = merge_evidence(contract_evidence, legal_evidence)
        return {
            "contract_evidence": contract_evidence,
            "merged_evidence": merged,
            "node_trace": [
                *state["node_trace"],
                NodeTrace(
                    node="evidence_merge",
                    status="success",
                    duration_ms=elapsed_ms(started_at),
                    summary=(
                        f"contract_count={len(contract_evidence)}, "
                        f"legal_count={len(legal_evidence)}"
                    ),
                ),
            ],
        }

