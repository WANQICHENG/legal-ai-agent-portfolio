"""Deterministic breach-clause review signals."""

from legal_skills.executors.base import BaseSkillExecutor
from legal_skills.models import SkillExecutionContext, SkillResult, SkillRiskItem


class BreachReviewExecutor(BaseSkillExecutor):
    skill_id = "breach_review"

    _SIGNALS = (
        (
            "breach_responsibility",
            "发现违约责任相关证据，需要审查责任安排是否清晰。",
            ("违约责任", "承担违约", "违约方"),
        ),
        (
            "liquidated_damages",
            "发现违约金或赔偿相关证据，需要审查计算与适用方式。",
            ("违约金", "赔偿", "损失"),
        ),
        (
            "liability_limitation",
            "发现责任限制相关证据，需要审查限制范围是否明确。",
            ("责任上限", "赔偿上限", "最高赔偿", "不超过"),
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
