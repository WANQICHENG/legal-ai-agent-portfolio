"""Capability profile for the existing commercial contract review skill."""

from app.agent_core.schemas import AgentSkillProfile, ReviewDimension

COMMERCIAL_LEGAL_REVIEW_PROFILE = AgentSkillProfile(
    name="commercial-legal.review",
    allowed_tools=frozenset({"contract_evidence_search", "contract_metadata"}),
    allowed_intents=frozenset({"contract_review"}),
    review_dimensions=(
        ReviewDimension.SERVICE_SCOPE,
        ReviewDimension.PAYMENT,
        ReviewDimension.TERM,
        ReviewDimension.RENEWAL,
        ReviewDimension.TERMINATION,
        ReviewDimension.LIABILITY,
    ),
    planner_instructions=(
        "仅规划商事合同审查所需的合同证据检索与元数据读取；不得生成法律结论或引用。"
    ),
    reasoner_instructions="后续阶段基于系统绑定的合同证据进行法律风险分析。",
    verifier_policy="后续阶段只接受可绑定到可信合同证据的风险事项。",
)
