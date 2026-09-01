"""Trusted product boundary for explicit Scene Skill and Review Mode input."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from functools import lru_cache

from .professional_policy import DEFAULT_PROFESSIONAL_POLICY_REGISTRY
from .resolver import SkillResolver
from .review_mode import (
    DEFAULT_REVIEW_MODE_REGISTRY,
    DEFAULT_REVIEW_MODE_RESOLVER,
    ReviewMode,
)
from .runtime_adapter import SkillRuntimeAdapter
from .runtime_context import AgentExecutionContext
from .scene_loader import load_skill_definitions
from .scene_registry import SkillRegistry


SCENE_SKILL_VERSION = "v1.0"
REVIEW_MODE_VERSION = "v1.0"
GENERIC_SKILL_ID = "generic"


class ProductReviewCode(StrEnum):
    INVALID_GENERIC_REVIEW_CONFIGURATION = "INVALID_GENERIC_REVIEW_CONFIGURATION"


class ProductReviewError(ValueError):
    def __init__(self, code: ProductReviewCode) -> None:
        self.code = code
        super().__init__(code.value)


@dataclass(frozen=True, slots=True)
class ProductReviewSelection:
    skill_id: str
    review_mode: str
    focus_dimensions: tuple[str, ...]
    custom_topic_count: int
    execution_context: AgentExecutionContext | None


def resolve_product_review(
    *,
    skill_id: str,
    review_mode: str,
    focus_dimensions: tuple[str, ...] = (),
    custom_topics: tuple[str, ...] = (),
) -> ProductReviewSelection:
    normalized_skill = skill_id.strip()
    normalized_mode = review_mode.strip()
    if normalized_skill == GENERIC_SKILL_ID:
        if (
            normalized_mode != ReviewMode.COMPREHENSIVE.value
            or focus_dimensions
            or custom_topics
        ):
            raise ProductReviewError(
                ProductReviewCode.INVALID_GENERIC_REVIEW_CONFIGURATION
            )
        return ProductReviewSelection(
            skill_id=GENERIC_SKILL_ID,
            review_mode=ReviewMode.COMPREHENSIVE.value,
            focus_dimensions=(),
            custom_topic_count=0,
            execution_context=None,
        )

    skill_context = _skill_resolver().resolve(
        normalized_skill,
        SCENE_SKILL_VERSION,
    )
    resolved_mode = DEFAULT_REVIEW_MODE_RESOLVER.resolve(
        mode_id=normalized_mode,
        mode_version=REVIEW_MODE_VERSION,
        skill_policy=skill_context.professional_policy,
        focus_dimensions=focus_dimensions or None,
        custom_topics=custom_topics or None,
    )
    execution_context = SkillRuntimeAdapter().adapt(
        skill_context,
        resolved_review_mode=resolved_mode,
        review_mode_resolver=DEFAULT_REVIEW_MODE_RESOLVER,
    )
    policy = execution_context.review_execution_policy
    assert policy is not None
    return ProductReviewSelection(
        skill_id=skill_context.skill_id,
        review_mode=policy.review_mode.value,
        focus_dimensions=policy.effective_review_dimensions,
        custom_topic_count=len(policy.custom_topics),
        execution_context=execution_context,
    )


@lru_cache
def _skill_resolver() -> SkillResolver:
    registry = SkillRegistry()
    for definition in load_skill_definitions():
        registry.register(definition)
    return SkillResolver(registry)


_SKILL_LABELS = {
    GENERIC_SKILL_ID: "通用合同审查",
    "saas_contract_review": "SaaS / 软件服务合同",
    "nda_review": "保密协议（NDA）",
    "service_agreement_review": "服务合同",
}

_MODE_PRESENTATION = {
    ReviewMode.COMPREHENSIVE: (
        "全面审查",
        "覆盖当前合同类型的主要法律与商业风险。",
    ),
    ReviewMode.PARTY_A: (
        "甲方立场审查",
        "重点识别对甲方不利的责任、履约和退出风险。",
    ),
    ReviewMode.PARTY_B: (
        "乙方立场审查",
        "重点识别乙方责任暴露、履约负担和经营限制。",
    ),
    ReviewMode.CLAUSE_FOCUSED: (
        "指定条款审查",
        "仅聚焦所选条款类型进行审查。",
    ),
    ReviewMode.CUSTOM: (
        "自定义审查",
        "在当前合同类型允许范围内关注自定义内容。",
    ),
}

_DIMENSION_LABELS = {
    "payment": "付款",
    "sla": "SLA",
    "auto_renewal": "自动续期",
    "service_suspension": "服务暂停",
    "liability": "责任限制",
    "indemnity": "赔偿",
    "intellectual_property": "知识产权",
    "data_protection": "数据保护",
    "termination": "终止",
    "data_return_or_deletion": "数据返还或删除",
    "dispute": "争议解决",
    "definition_of_confidential_information": "保密信息定义",
    "confidentiality_obligation": "保密义务",
    "permitted_use": "允许使用",
    "permitted_disclosure": "允许披露",
    "exceptions": "保密例外",
    "duration": "保密期限",
    "return_or_destruction": "返还或销毁",
    "breach": "违约",
    "remedies": "救济",
    "scope": "服务范围",
    "delivery": "交付",
    "acceptance": "验收",
    "change_control": "变更控制",
}


def product_review_options() -> dict[str, list[dict[str, object]]]:
    skills: list[dict[str, object]] = [{
        "id": GENERIC_SKILL_ID,
        "label": _SKILL_LABELS[GENERIC_SKILL_ID],
        "review_dimensions": [],
        "professional": False,
    }]
    policy_by_id = {
        policy.skill_id: policy
        for policy in DEFAULT_PROFESSIONAL_POLICY_REGISTRY.list()
    }
    for skill_id in (
        "saas_contract_review",
        "nda_review",
        "service_agreement_review",
    ):
        policy = policy_by_id[skill_id]
        skills.append({
            "id": policy.skill_id,
            "label": _SKILL_LABELS[policy.skill_id],
            "review_dimensions": [
                {"id": item, "label": _DIMENSION_LABELS[item]}
                for item in policy.review_dimensions
            ],
            "professional": True,
        })
    modes = []
    for definition in DEFAULT_REVIEW_MODE_REGISTRY.list():
        label, description = _MODE_PRESENTATION[definition.mode_id]
        modes.append({
            "id": definition.mode_id.value,
            "label": label,
            "description": description,
            "requires_focus_dimensions": definition.requires_focus_dimensions,
            "allows_custom_topics": definition.allows_custom_topics,
        })
    return {"skills": skills, "review_modes": modes}
