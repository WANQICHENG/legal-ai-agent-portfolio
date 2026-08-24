from __future__ import annotations

import pytest

from legal_skills.executors import (
    BaseSkillExecutor,
    SkillExecutionError,
    register_builtin_executors,
)
from legal_skills.loader import DATASETS_ROOT, load_skills
from legal_skills.models import (
    ContractEvidenceFragment,
    SkillExecutionContext,
    SkillExecutionValidationError,
    SkillResult,
    SkillRiskItem,
)
from legal_skills.registry import LegalSkillRegistry
from legal_skills.service import LegalSkillExecutionService


def execution_service() -> LegalSkillExecutionService:
    registry = LegalSkillRegistry()
    for skill in load_skills():
        registry.register(skill)
    register_builtin_executors(registry)
    return LegalSkillExecutionService(registry)


def fragment(evidence_id: str, quote: str) -> ContractEvidenceFragment:
    return ContractEvidenceFragment(evidence_id=evidence_id, quote=quote)


def test_payment_executor_detects_basic_review_signals() -> None:
    result = execution_service().execute(
        "payment_review",
        contract_evidence=(
            fragment("E1", "甲方应在收到发票后九十日内支付全部费用。"),
            fragment("E2", "逾期付款的，应承担逾期责任。"),
        ),
    )

    assert result.skill_id == "payment_review"
    assert result.status == "completed"
    assert {item.risk_category for item in result.risk_items} == {
        "payment_terms",
        "payment_delay",
        "payment_condition",
        "overdue_liability",
    }
    assert 0.0 < result.confidence <= 1.0


def test_renewal_executor_detects_basic_review_signals() -> None:
    result = execution_service().execute(
        "renewal_review",
        contract_evidence=(
            fragment(
                "E1",
                "合同到期后自动续期，任一方不续约应提前书面通知。",
            ),
        ),
    )

    assert {item.risk_category for item in result.risk_items} == {
        "automatic_renewal",
        "notice_period",
        "termination_method",
    }
    assert all(item.evidence_ids == ("E1",) for item in result.risk_items)


def test_breach_executor_detects_basic_review_signals() -> None:
    result = execution_service().execute(
        "breach_review",
        contract_evidence=(
            fragment(
                "E1",
                "违约方应承担违约责任并赔偿损失，最高赔偿不超过合同金额。",
            ),
        ),
    )

    assert {item.risk_category for item in result.risk_items} == {
        "breach_responsibility",
        "liquidated_damages",
        "liability_limitation",
    }
    assert result.required_evidence == (
        "contract_clause",
        "liability_clause",
    )


def test_result_evidence_ids_are_bound_to_supplied_fragments() -> None:
    supplied = (
        fragment("E1", "付款期限为九十日。"),
        fragment("E2", "付款条件为收到发票。"),
    )

    result = execution_service().execute(
        "payment_review",
        contract_evidence=supplied,
    )

    available = {item.evidence_id for item in supplied}
    assert result.risk_items
    assert all(
        set(item.evidence_ids) <= available
        for item in result.risk_items
    )


@pytest.mark.parametrize("evidence_id", ["E0", "E999-new", "L1", ""])
def test_invalid_contract_evidence_id_is_rejected(evidence_id: str) -> None:
    with pytest.raises(
        SkillExecutionValidationError,
        match="existing E identifier",
    ):
        fragment(evidence_id, "付款期限证据片段。")


def test_empty_contract_evidence_fails_explicitly() -> None:
    with pytest.raises(
        SkillExecutionError,
        match="requires contract evidence",
    ):
        execution_service().execute(
            "payment_review",
            contract_evidence=(),
        )


class UnsafeExecutor(BaseSkillExecutor):
    skill_id = "payment_review"

    def _execute(self, context: SkillExecutionContext) -> SkillResult:
        return SkillResult(
            skill_id=self.skill_id,
            risk_items=(
                SkillRiskItem(
                    risk_category="payment_delay",
                    description="不安全测试结果。",
                    evidence_ids=("E99",),
                ),
            ),
            required_evidence=context.skill.required_evidence,
            confidence=1.0,
            status="completed",
        )


def test_executor_cannot_generate_new_evidence_id() -> None:
    registry = LegalSkillRegistry()
    registry.load_skill(DATASETS_ROOT / "payment_review.json")
    registry.register_executor("payment_review", UnsafeExecutor)
    service = LegalSkillExecutionService(registry)

    with pytest.raises(
        SkillExecutionValidationError,
        match="unknown evidence_id",
    ):
        service.execute(
            "payment_review",
            contract_evidence=(
                fragment("E1", "付款期限为九十日。"),
            ),
        )


def test_registry_keeps_metadata_and_executor_mapping_separate() -> None:
    registry = LegalSkillRegistry()
    skill = registry.load_skill(DATASETS_ROOT / "payment_review.json")

    assert registry.get_executor_type(skill.skill_id) is None
    registry.register_executor("payment_review", UnsafeExecutor)

    assert registry.get_skill("payment_review") is skill
    assert registry.get_executor_type("payment_review") is UnsafeExecutor
    assert "executor" not in registry.metadata()[0]
