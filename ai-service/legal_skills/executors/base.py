"""Pure deterministic execution interface for declarative Legal Skills."""

from __future__ import annotations

from abc import ABC, abstractmethod

from legal_skills.models import (
    SkillExecutionContext,
    SkillExecutionValidationError,
    SkillResult,
    SkillRiskItem,
)


class SkillExecutionError(ValueError):
    """Raised when a Skill cannot safely execute in the supplied context."""


class BaseSkillExecutor(ABC):
    skill_id: str

    def execute(self, context: SkillExecutionContext) -> SkillResult:
        if context.skill.skill_id != self.skill_id:
            raise SkillExecutionError(
                "executor skill_id does not match execution context"
            )
        if context.skill.status != "active":
            raise SkillExecutionError("inactive legal skill cannot execute")
        if not context.contract_evidence:
            raise SkillExecutionError(
                "contract review skill requires contract evidence"
            )

        result = self._execute(context)
        self._validate_result(result, context)
        return result

    @abstractmethod
    def _execute(self, context: SkillExecutionContext) -> SkillResult:
        """Return deterministic review signals without external calls."""

    def build_result(
        self,
        context: SkillExecutionContext,
        risk_items: list[SkillRiskItem],
    ) -> SkillResult:
        matched_dimensions = {item.risk_category for item in risk_items}
        dimension_count = max(1, len(context.skill.risk_dimensions))
        return SkillResult(
            skill_id=context.skill.skill_id,
            risk_items=tuple(risk_items),
            required_evidence=context.skill.required_evidence,
            confidence=min(1.0, len(matched_dimensions) / dimension_count),
            status="completed" if risk_items else "insufficient_evidence",
        )

    @staticmethod
    def matching_contract_ids(
        context: SkillExecutionContext,
        keywords: tuple[str, ...],
    ) -> tuple[str, ...]:
        return tuple(
            evidence.evidence_id
            for evidence in context.contract_evidence
            if any(
                keyword.casefold() in evidence.quote.casefold()
                for keyword in keywords
            )
        )

    @staticmethod
    def _validate_result(
        result: SkillResult,
        context: SkillExecutionContext,
    ) -> None:
        if result.skill_id != context.skill.skill_id:
            raise SkillExecutionValidationError(
                "skill result references an unexpected skill_id"
            )
        if result.required_evidence != context.skill.required_evidence:
            raise SkillExecutionValidationError(
                "skill result required_evidence differs from skill metadata"
            )
        available_ids = {
            item.evidence_id for item in context.contract_evidence
        } | {
            item.evidence_id for item in context.legal_evidence
        }
        allowed_categories = set(context.skill.risk_dimensions)
        for item in result.risk_items:
            if item.risk_category not in allowed_categories:
                raise SkillExecutionValidationError(
                    "skill result contains an undeclared risk category"
                )
            if any(
                evidence_id not in available_ids
                for evidence_id in item.evidence_ids
            ):
                raise SkillExecutionValidationError(
                    "skill result references an unknown evidence_id"
                )
        expected_status = (
            "completed" if result.risk_items else "insufficient_evidence"
        )
        if result.status != expected_status:
            raise SkillExecutionValidationError(
                "skill result status does not match risk items"
            )
