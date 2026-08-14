"""Placeholder contract-review skill with no legal rules yet."""

from typing import Any

from app.skill.base import LegalSkill
from app.skill.registry import register_skill


class ContractReviewSkill(LegalSkill):
    name = "contract_review"
    description = "合同风险审查技能"

    def execute(self, **kwargs: Any) -> dict[str, str]:
        return {
            "skill": self.name,
            "status": "not implemented",
        }


contract_review_skill = register_skill(ContractReviewSkill())

