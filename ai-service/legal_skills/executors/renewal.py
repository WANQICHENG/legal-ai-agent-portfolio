"""Deterministic renewal-clause review signals."""

from legal_skills.executors.base import BaseSkillExecutor
from legal_skills.models import SkillExecutionContext, SkillResult, SkillRiskItem


class RenewalReviewExecutor(BaseSkillExecutor):
    skill_id = "renewal_review"

    _SIGNALS = (
        (
            "automatic_renewal",
            "发现自动续期相关证据，需要审查续期机制是否表达清晰。",
            ("自动续期", "自动续约", "自动延续"),
        ),
        (
            "notice_period",
            "发现续期通知相关证据，需要审查通知期限是否明确。",
            ("提前", "通知期限", "日前通知", "不续约通知"),
        ),
        (
            "termination_method",
            "发现终止或不续约方式相关证据，需要审查操作方式是否明确。",
            ("不续约", "终止", "解除", "书面通知"),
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
