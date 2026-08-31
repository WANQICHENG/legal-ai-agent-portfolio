"""Deterministic mapping from contract-risk language to legal metadata scope."""

from __future__ import annotations

from dataclasses import dataclass

from .retrieval_models import LegalIntent


@dataclass(frozen=True, slots=True)
class LegalIntentProfile:
    intent: LegalIntent
    categories: tuple[str, ...]
    preferred_laws: tuple[str, ...]
    keywords: tuple[str, ...]


_PROFILES = {
    LegalIntent.PAYMENT: LegalIntentProfile(
        LegalIntent.PAYMENT,
        ("contract",),
        ("中华人民共和国民法典",),
        ("付款", "支付", "价款", "履行", "payment"),
    ),
    LegalIntent.BREACH: LegalIntentProfile(
        LegalIntent.BREACH,
        ("contract",),
        ("中华人民共和国民法典",),
        ("违约", "不履行", "补救", "赔偿", "breach"),
    ),
    LegalIntent.TERMINATION: LegalIntentProfile(
        LegalIntent.TERMINATION,
        ("contract",),
        ("中华人民共和国民法典",),
        ("解除", "终止", "解除权", "催告", "termination"),
    ),
    LegalIntent.LIABILITY: LegalIntentProfile(
        LegalIntent.LIABILITY,
        ("contract",),
        ("中华人民共和国民法典",),
        ("责任", "损失", "赔偿", "违约金", "liability"),
    ),
    LegalIntent.CONFIDENTIALITY: LegalIntentProfile(
        LegalIntent.CONFIDENTIALITY,
        ("contract", "privacy", "data_security"),
        (
            "中华人民共和国民法典",
            "中华人民共和国个人信息保护法",
            "中华人民共和国数据安全法",
        ),
        ("保密", "秘密", "泄露", "confidentiality"),
    ),
    LegalIntent.IP: LegalIntentProfile(
        LegalIntent.IP,
        ("contract",),
        ("中华人民共和国民法典",),
        ("知识产权", "著作权", "许可", "成果", "intellectual property"),
    ),
    LegalIntent.DATA_PROTECTION: LegalIntentProfile(
        LegalIntent.DATA_PROTECTION,
        ("privacy", "data_security"),
        (
            "中华人民共和国个人信息保护法",
            "中华人民共和国数据安全法",
        ),
        ("个人信息", "数据处理", "数据安全", "保护措施", "data protection"),
    ),
}

_ALIASES = {
    LegalIntent.DATA_PROTECTION: (
        "个人信息",
        "数据保护",
        "数据处理",
        "数据安全",
        "隐私",
        "data protection",
    ),
    LegalIntent.CONFIDENTIALITY: ("保密", "秘密", "confidentiality", "nda"),
    LegalIntent.IP: ("知识产权", "著作权", "商标", "专利", "intellectual property"),
    LegalIntent.TERMINATION: ("解除", "终止", "解除权", "termination"),
    LegalIntent.PAYMENT: ("付款", "支付", "价款", "payment"),
    LegalIntent.BREACH: ("违约责任", "违约", "不履行", "breach"),
    LegalIntent.LIABILITY: ("责任限制", "赔偿责任", "损害赔偿", "liability"),
}


def profile_for_intent(intent: LegalIntent | str) -> LegalIntentProfile:
    return _PROFILES[LegalIntent(str(intent))]


def map_legal_intent(
    query_text: str,
    *,
    risk_category: str | None = None,
) -> LegalIntentProfile:
    text = " ".join(
        value for value in (risk_category, query_text) if value
    ).casefold()
    for intent, aliases in _ALIASES.items():
        if any(alias.casefold() in text for alias in aliases):
            return _PROFILES[intent]
    raise ValueError("legal intent is outside the supported P2.5 scope")
