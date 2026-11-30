"""Agent node for isolated deterministic Legal Skill execution."""

from __future__ import annotations

from typing import Any

from app.agent_core.errors import AgentSkillIntegrationError
from app.agent_core.skill_risk_adapter import SkillRiskEvaluationAdapter
from app.agent_core.state import AgentState
from app.agent_core.tracing import NodeTrace, elapsed_ms, trace_started
from legal_skills.executors.base import SkillExecutionError
from legal_skills.models import (
    ContractEvidenceFragment,
    LegalEvidenceFragment,
    SkillExecutionValidationError,
)
from legal_skills.service import LegalSkillExecutionService


class SkillExecutionNode:
    def __init__(
        self,
        service: LegalSkillExecutionService,
        adapter: SkillRiskEvaluationAdapter | None = None,
    ) -> None:
        self._service = service
        self._adapter = adapter or SkillRiskEvaluationAdapter()

    async def execute(self, state: AgentState) -> dict[str, Any]:
        started_at = trace_started()
        selected_skill = state["selected_skill"]
        contract_evidence = list(state["evidence_pool"])
        legal_evidence = list(state["legal_evidence"])

        if selected_skill is None or not contract_evidence:
            return {
                "skill_result": None,
                "skill_evaluated_issues": [],
                "node_trace": [
                    *state["node_trace"],
                    NodeTrace(
                        node="skill_execution",
                        status="skipped",
                        duration_ms=elapsed_ms(started_at),
                        summary=(
                            f"selected_skill={selected_skill or 'none'}, "
                            f"contract_evidence={len(contract_evidence)}"
                        ),
                    ),
                ],
            }

        try:
            result = self._service.execute(
                selected_skill,
                contract_evidence=tuple(
                    ContractEvidenceFragment(
                        evidence_id=entry.evidence_id,
                        quote=entry.evidence.quote,
                    )
                    for entry in contract_evidence
                ),
                legal_evidence=tuple(
                    LegalEvidenceFragment(
                        evidence_id=entry.evidence_id,
                        law_name=entry.evidence.law_name,
                        article_number=entry.evidence.article_number,
                        content=entry.evidence.content,
                    )
                    for entry in legal_evidence
                ),
            )
            evaluated_issues = self._adapter.adapt(
                result,
                contract_evidence=contract_evidence,
                legal_evidence=legal_evidence,
                expected_document_id=state["runtime"].document_id,
            )
        except (
            LookupError,
            SkillExecutionError,
            SkillExecutionValidationError,
        ) as exc:
            raise AgentSkillIntegrationError(
                "legal skill execution failed"
            ) from exc

        return {
            "skill_result": result,
            "skill_evaluated_issues": evaluated_issues,
            "node_trace": [
                *state["node_trace"],
                NodeTrace(
                    node="skill_execution",
                    status="success",
                    duration_ms=elapsed_ms(started_at),
                    summary=(
                        f"selected_skill={selected_skill}, "
                        f"risk_count={len(result.risk_items)}, "
                        f"evaluated_count={len(evaluated_issues)}"
                    ),
                ),
            ],
        }
