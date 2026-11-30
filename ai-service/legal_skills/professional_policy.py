"""Registry-owned professional behavior for the three scene-level Skills."""

from __future__ import annotations

import re
from dataclasses import dataclass


_IDENTIFIER = re.compile(r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$")
_RISK_IDENTIFIER = re.compile(r"^[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*$")
_POLICY_VERSION = re.compile(r"^[1-9][0-9]*\.[0-9]+$")


class ProfessionalSkillPolicyError(ValueError):
    """Raised when a trusted professional policy is invalid or unavailable."""


@dataclass(frozen=True, slots=True)
class ProfessionalSkillPolicy:
    """Immutable professional review configuration; never LLM-owned."""

    skill_id: str
    skill_version: str
    review_dimensions: tuple[str, ...]
    risk_taxonomy: tuple[str, ...]
    contract_retrieval_scope: tuple[str, ...]
    legal_retrieval_scope: tuple[str, ...]
    required_review_topics: tuple[str, ...]
    recommendation_policy: tuple[str, ...]
    policy_version: str
    legal_basis_insufficient_allowed: bool = True

    def __post_init__(self) -> None:
        for field in (
            "skill_id",
            "review_dimensions",
            "contract_retrieval_scope",
            "legal_retrieval_scope",
            "required_review_topics",
            "recommendation_policy",
        ):
            values = (getattr(self, field),) if field == "skill_id" else getattr(self, field)
            if any(not isinstance(value, str) or _IDENTIFIER.fullmatch(value) is None for value in values):
                raise ProfessionalSkillPolicyError(f"{field} contains an invalid identifier")
            if field != "skill_id" and (not values or len(values) != len(set(values))):
                raise ProfessionalSkillPolicyError(f"{field} must be non-empty and unique")
        if re.fullmatch(r"^v[1-9][0-9]*\.[0-9]+$", self.skill_version) is None:
            raise ProfessionalSkillPolicyError("skill_version is invalid")
        if _POLICY_VERSION.fullmatch(self.policy_version) is None:
            raise ProfessionalSkillPolicyError("policy_version is invalid")
        if not self.risk_taxonomy or len(self.risk_taxonomy) != len(set(self.risk_taxonomy)):
            raise ProfessionalSkillPolicyError("risk_taxonomy must be non-empty and unique")
        if any(_RISK_IDENTIFIER.fullmatch(value) is None for value in self.risk_taxonomy):
            raise ProfessionalSkillPolicyError("risk_taxonomy contains an invalid identifier")
        if not isinstance(self.legal_basis_insufficient_allowed, bool):
            raise ProfessionalSkillPolicyError("legal evidence policy must be boolean")

    def to_dict(self) -> dict[str, object]:
        return {
            "skill_id": self.skill_id,
            "skill_version": self.skill_version,
            "review_dimensions": list(self.review_dimensions),
            "risk_taxonomy": list(self.risk_taxonomy),
            "contract_retrieval_scope": list(self.contract_retrieval_scope),
            "legal_retrieval_scope": list(self.legal_retrieval_scope),
            "required_review_topics": list(self.required_review_topics),
            "recommendation_policy": list(self.recommendation_policy),
            "policy_version": self.policy_version,
            "legal_basis_insufficient_allowed": self.legal_basis_insufficient_allowed,
        }


class ProfessionalSkillPolicyRegistry:
    """Fail-closed registry keyed by an explicitly selected Skill version."""

    def __init__(self, policies: tuple[ProfessionalSkillPolicy, ...]) -> None:
        self._policies: dict[tuple[str, str], ProfessionalSkillPolicy] = {}
        for policy in policies:
            key = (policy.skill_id, policy.skill_version)
            if key in self._policies:
                raise ProfessionalSkillPolicyError("duplicate professional policy")
            self._policies[key] = policy

    def get(self, skill_id: str, skill_version: str) -> ProfessionalSkillPolicy:
        policy = self._policies.get((skill_id, skill_version))
        if policy is None:
            raise ProfessionalSkillPolicyError("PROFESSIONAL_POLICY_NOT_FOUND")
        return policy

    def list(self) -> tuple[ProfessionalSkillPolicy, ...]:
        return tuple(self._policies[key] for key in sorted(self._policies))


_CONTRACT_QUERIES = {
    "payment_terms": "付款 费用 发票 支付条件 payment fees invoice",
    "service_levels": "服务水平 SLA 可用性 服务积分 service level availability credits",
    "renewal_suspension": "自动续期 服务暂停 恢复 termination suspension renewal",
    "liability_indemnity": "责任上限 赔偿 补偿 间接损失 liability indemnity",
    "ip_data": "知识产权 数据保护 安全事件 intellectual property data protection",
    "termination_data_exit": "合同终止 数据返还 删除 迁移 termination data return deletion",
    "confidential_definition": "保密信息 定义 标识 confidential information definition",
    "permitted_use_disclosure": "允许使用 允许披露 接收方 permitted use disclosure",
    "exceptions_ip": "保密例外 知识产权 exceptions intellectual property",
    "duration_return": "保密期限 返还 销毁 duration return destruction",
    "breach_remedies": "违反保密 违约救济 损害赔偿 breach remedies",
    "dispute": "争议解决 管辖 dispute resolution jurisdiction",
    "scope_delivery": "服务范围 交付物 里程碑 scope deliverables milestone",
    "acceptance_payment": "验收标准 付款触发 acceptance payment trigger",
    "change_control": "需求变更 费用工期 change control",
    "breach_liability": "违约 补救期 责任上限 breach liability cure",
    "indemnity_ip": "赔偿 知识产权 第三方索赔 indemnity intellectual property",
    "termination_dispute": "解除 终止 争议解决 termination dispute",
}

_LAW_NAMES = {
    "civil_code_contract": "中华人民共和国民法典",
    "personal_information_protection": "中华人民共和国个人信息保护法",
    "data_security": "中华人民共和国数据安全法",
}


def contract_query_for_scope(scope_id: str) -> str:
    try:
        return _CONTRACT_QUERIES[scope_id]
    except KeyError as exc:
        raise ProfessionalSkillPolicyError("UNKNOWN_CONTRACT_RETRIEVAL_SCOPE") from exc


def law_names_for_scope(scope_ids: tuple[str, ...]) -> tuple[str, ...]:
    try:
        return tuple(_LAW_NAMES[item] for item in scope_ids)
    except KeyError as exc:
        raise ProfessionalSkillPolicyError("UNKNOWN_LEGAL_RETRIEVAL_SCOPE") from exc


_POLICIES = (
    ProfessionalSkillPolicy(
        skill_id="saas_contract_review",
        skill_version="v1.0",
        review_dimensions=(
            "payment", "sla", "auto_renewal", "service_suspension", "liability",
            "indemnity", "intellectual_property", "data_protection", "termination",
            "data_return_or_deletion", "dispute",
        ),
        risk_taxonomy=(
            "PAYMENT_RISK", "SLA_RISK", "AUTO_RENEWAL_RISK", "SERVICE_SUSPENSION_RISK",
            "LIABILITY_RISK", "INDEMNITY_RISK", "INTELLECTUAL_PROPERTY_RISK",
            "DATA_PROTECTION_RISK", "TERMINATION_RISK", "DATA_EXIT_RISK", "DISPUTE_RISK",
        ),
        contract_retrieval_scope=(
            "payment_terms", "service_levels", "renewal_suspension",
            "liability_indemnity", "ip_data", "termination_data_exit",
        ),
        legal_retrieval_scope=(
            "civil_code_contract", "personal_information_protection", "data_security",
        ),
        required_review_topics=(
            "payment", "sla", "auto_renewal", "service_suspension", "liability",
            "indemnity", "intellectual_property", "data_protection", "termination",
            "data_return_or_deletion", "dispute",
        ),
        recommendation_policy=(
            "sla_clarity", "service_credits", "liability_cap",
            "data_incident_responsibility", "termination_data_exit",
        ),
        policy_version="1.0",
    ),
    ProfessionalSkillPolicy(
        skill_id="nda_review",
        skill_version="v1.0",
        review_dimensions=(
            "definition_of_confidential_information", "confidentiality_obligation",
            "permitted_use", "permitted_disclosure", "exceptions",
            "intellectual_property", "duration", "return_or_destruction",
            "breach", "remedies", "dispute",
        ),
        risk_taxonomy=(
            "CONFIDENTIAL_INFORMATION_DEFINITION_RISK", "CONFIDENTIALITY_OBLIGATION_RISK",
            "PERMITTED_USE_RISK", "PERMITTED_DISCLOSURE_RISK", "EXCEPTIONS_RISK",
            "INTELLECTUAL_PROPERTY_RISK", "DURATION_RISK", "RETURN_OR_DESTRUCTION_RISK",
            "BREACH_RISK", "REMEDIES_RISK", "DISPUTE_RISK",
        ),
        contract_retrieval_scope=(
            "confidential_definition", "permitted_use_disclosure", "exceptions_ip",
            "duration_return", "breach_remedies", "dispute",
        ),
        legal_retrieval_scope=(
            "civil_code_contract", "personal_information_protection",
        ),
        required_review_topics=(
            "definition_of_confidential_information", "confidentiality_obligation",
            "permitted_use", "permitted_disclosure", "exceptions",
            "intellectual_property", "duration", "return_or_destruction",
            "breach", "remedies", "dispute",
        ),
        recommendation_policy=(
            "definition_precision", "permitted_disclosure", "confidentiality_duration",
            "return_or_destruction", "remedies",
        ),
        policy_version="1.0",
    ),
    ProfessionalSkillPolicy(
        skill_id="service_agreement_review",
        skill_version="v1.0",
        review_dimensions=(
            "scope", "delivery", "acceptance", "payment", "change_control", "breach",
            "liability", "indemnity", "intellectual_property", "termination", "dispute",
        ),
        risk_taxonomy=(
            "SCOPE_RISK", "DELIVERY_RISK", "ACCEPTANCE_RISK", "PAYMENT_RISK",
            "CHANGE_CONTROL_RISK", "BREACH_RISK", "LIABILITY_RISK", "INDEMNITY_RISK",
            "INTELLECTUAL_PROPERTY_RISK", "TERMINATION_RISK", "DISPUTE_RISK",
        ),
        contract_retrieval_scope=(
            "scope_delivery", "acceptance_payment", "change_control",
            "breach_liability", "indemnity_ip", "termination_dispute",
        ),
        legal_retrieval_scope=("civil_code_contract",),
        required_review_topics=(
            "scope", "delivery", "acceptance", "payment", "change_control", "breach",
            "liability", "indemnity", "intellectual_property", "termination", "dispute",
        ),
        recommendation_policy=(
            "scope_deliverable_precision", "acceptance_standard", "payment_trigger",
            "change_control", "breach_termination",
        ),
        policy_version="1.0",
    ),
)

DEFAULT_PROFESSIONAL_POLICY_REGISTRY = ProfessionalSkillPolicyRegistry(_POLICIES)
