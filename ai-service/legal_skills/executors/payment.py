"""Deterministic payment-clause review signals."""

from legal_skills.executors.base import BaseSkillExecutor
from legal_skills.models import SkillExecutionContext, SkillResult, SkillRiskItem


class PaymentReviewExecutor(BaseSkillExecutor):
    skill_id = "payment_review"

    _SIGNALS = (
        (
            "payment_terms",
            "发现付款安排相关证据，需要审查付款义务是否表达清晰。",
            ("付款", "支付", "价款", "费用"),
        ),
        (
            "payment_delay",
            "发现付款期限相关证据，需要审查期限表达是否完整。",
            ("日内", "付款期限", "到期", "支付期限"),
        ),
        (
            "payment_condition",
            "发现付款条件相关证据，需要审查条件与付款义务的衔接。",
            ("发票", "验收", "付款条件", "支付条件"),
        ),
        (
            "overdue_liability",
            "发现逾期责任相关证据，需要审查责任安排是否明确。",
            ("逾期", "滞纳金", "逾期付款", "付款违约"),
        ),
    )

    def _execute(self, context: SkillExecutionContext) -> SkillResult:
        items = [
            SkillRiskItem(
                risk_category=category,
                description=description,
                evidence_ids=evidence_ids,
            )
            for category, description, keywords in self._SIGNALS
            if (
                evidence_ids := self.matching_contract_ids(context, keywords)
            )
        ]
        return self.build_result(context, items)
