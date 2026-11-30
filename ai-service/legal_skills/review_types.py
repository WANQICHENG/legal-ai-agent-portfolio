"""Public product metadata and selection mapping; no new Skill runtime."""

from .product_integration import product_review_options, resolve_product_review
from .scene_loader import load_skill_definitions

_PRESENTATION = {
    "saas_contract_review": ("SaaS 服务合同审查", "关注付款、服务水平、退出机制、责任限制与数据保护。"),
    "nda_review": ("NDA 保密协议审查", "关注保密信息、保密期限、资料返还或销毁，以及违约与救济。"),
    "service_agreement_review": ("服务协议审查", "关注服务交付、付款、合同终止与责任分配。"),
}
_MODES = (
    ("comprehensive", "综合审查", "覆盖该合同类型现有的主要风险维度。", "comprehensive"),
    ("risk_scan", "风险扫描", "识别主要风险；当前复用综合审查，不承诺更短耗时或独立快速模型。", "comprehensive"),
    ("clause_focused", "条款专项", "仅审查选中的条款维度，请至少选择一项。", "clause_focused"),
    ("revision_advice", "修改建议", "规划中：仅展示产品定义，暂不支持独立启动。", None),
)


def review_types() -> list[dict[str, object]]:
    definitions = {item.skill_id: item for item in load_skill_definitions()}
    options = {item["id"]: item for item in product_review_options()["skills"]}
    return [{
        "review_type_id": skill_id, "display_name": label,
        "description": description,
        "supported_contract_types": list(definitions[skill_id].contract_types),
        "default_skill_id": skill_id,
        "available_review_modes": [mode for mode, _, _, runtime in _MODES if runtime],
        "review_modes": [{
            "id": mode, "display_name": name, "description": detail,
            "enabled": runtime is not None, "runtime_mode": runtime,
            "requires_focus_dimensions": mode == "clause_focused",
        } for mode, name, detail, runtime in _MODES],
        "review_dimensions": options[skill_id]["review_dimensions"],
    } for skill_id, (label, description) in _PRESENTATION.items()]


def resolve_review_type(review_type_id: str, mode: str, focus_dimensions: tuple[str, ...] = ()) -> dict[str, object]:
    if review_type_id not in _PRESENTATION:
        raise ValueError("INVALID_REVIEW_TYPE")
    runtime_modes = {item[0]: item[3] for item in _MODES}
    if mode not in runtime_modes:
        raise ValueError("INVALID_PRODUCT_REVIEW_MODE")
    runtime_mode = runtime_modes[mode]
    if runtime_mode is None:
        raise ValueError("REVIEW_MODE_NOT_AVAILABLE")
    if runtime_mode != "clause_focused" and focus_dimensions:
        raise ValueError("FOCUS_DIMENSIONS_NOT_ALLOWED")
    selection = resolve_product_review(
        skill_id=review_type_id, review_mode=runtime_mode,
        focus_dimensions=focus_dimensions,
    )
    return {
        "skillId": selection.skill_id, "reviewMode": selection.review_mode,
        "focusDimensions": list(selection.focus_dimensions) if runtime_mode == "clause_focused" else [],
        "customTopics": [],
    }
