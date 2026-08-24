"""Explicit mappings for the sample-only deterministic Skill executors."""

from legal_skills.executors.base import BaseSkillExecutor, SkillExecutionError
from legal_skills.executors.breach import BreachReviewExecutor
from legal_skills.executors.payment import PaymentReviewExecutor
from legal_skills.executors.renewal import RenewalReviewExecutor
from legal_skills.registry import LegalSkillRegistry


def register_builtin_executors(registry: LegalSkillRegistry) -> None:
    """Bind executor classes explicitly; JSON templates never contain Python paths."""

    registry.register_executor("payment_review", PaymentReviewExecutor)
    registry.register_executor("renewal_review", RenewalReviewExecutor)
    registry.register_executor("breach_review", BreachReviewExecutor)


__all__ = [
    "BaseSkillExecutor",
    "BreachReviewExecutor",
    "PaymentReviewExecutor",
    "RenewalReviewExecutor",
    "SkillExecutionError",
    "register_builtin_executors",
]
