from __future__ import annotations

import asyncio
from dataclasses import FrozenInstanceError, replace
import json
from pathlib import Path
import sys
from typing import Any

_REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
if str(_REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPOSITORY_ROOT))

import pytest

from app.agent_core.citation_builder import build_legal_citation
from app.agent_core.errors import AgentReasoningError
from app.agent_core.nodes.evidence_collector import _planned_calls
from app.agent_core.nodes.legal_reasoner import LegalReasoner
from app.agent_core.runner import AgentCoreRunner
from app.agent_core.schemas import (
    AgentPlan,
    AgentReviewExecutionPolicy,
    EvidenceEntry,
    LegalEvidence,
    LegalEvidenceEntry,
    VerifiedAgentResult,
)
from app.schemas.evidence import ContractEvidence
from evaluation.review_mode_eval import run_review_mode_evaluation
from legal_skills.resolver import SkillResolver
from legal_skills.review_mode import (
    DEFAULT_REVIEW_MODE_REGISTRY,
    DEFAULT_REVIEW_MODE_RESOLVER,
    ReviewMode,
    ReviewModeRegistry,
    ReviewModeResolver,
    ReviewModeStatus,
    ReviewModeResolutionCode,
    ReviewModeResolutionError,
    ReviewPerspective,
)
from legal_skills.runtime_adapter import SkillRuntimeAdapter
from legal_skills.scene_loader import load_skill_definitions
from legal_skills.scene_registry import SkillRegistry


class CapturingGraph:
    def __init__(self) -> None:
        self.states: list[dict[str, Any]] = []

    async def ainvoke(self, input: dict[str, Any]) -> dict[str, Any]:
        self.states.append(input)
        return {
            **input,
            "final_result": VerifiedAgentResult(summary="no verified risk", issues=[]),
        }


class PerspectiveLLM:
    def __init__(self) -> None:
        self.messages: list[str] = []

    async def chat_json(
        self, message: str, *, max_tokens: int = 4096, timeout_seconds: float = 60.0
    ) -> str:
        self.messages.append(message)
        party_a = '"perspective": "party_a"' in message
        return json.dumps({"issues": [{
            "clause": "责任限制",
            "risk": "甲方救济受限" if party_a else "乙方责任暴露过高",
            "severity": "high" if party_a else "medium",
            "evidence_ids": ["E1"],
            "suggestion": "增加甲方例外救济" if party_a else "保留乙方责任上限",
            "risk_category": "LIABILITY_RISK",
            "recommendation_focus": "liability_cap",
        }]}, ensure_ascii=False)


def _registry() -> SkillRegistry:
    registry = SkillRegistry()
    for definition in load_skill_definitions():
        registry.register(definition)
    return registry


def _skill_context(skill_id: str):
    return SkillResolver(_registry()).resolve(skill_id, "v1.0")


def _execution_context(
    skill_id: str,
    mode: ReviewMode,
    *,
    focus_dimensions: tuple[str, ...] = (),
    custom_topics: tuple[str, ...] = (),
):
    skill_context = _skill_context(skill_id)
    resolved = DEFAULT_REVIEW_MODE_RESOLVER.resolve(
        mode_id=mode,
        mode_version="v1.0",
        skill_policy=skill_context.professional_policy,
        focus_dimensions=focus_dimensions or None,
        custom_topics=custom_topics or None,
    )
    return SkillRuntimeAdapter(
        request_id_factory=lambda: f"p3-8-{skill_id}-{mode.value}",
    ).adapt(
        skill_context,
        resolved_review_mode=resolved,
        review_mode_resolver=DEFAULT_REVIEW_MODE_RESOLVER,
    )


def _runtime_state(
    skill_id: str,
    mode: ReviewMode,
    *,
    focus_dimensions: tuple[str, ...] = (),
    custom_topics: tuple[str, ...] = (),
) -> dict[str, Any]:
    graph = CapturingGraph()
    asyncio.run(AgentCoreRunner(graph).run(
        user_id=1,
        document_id="same-contract",
        question="Review the same contract.",
        execution_context=_execution_context(
            skill_id,
            mode,
            focus_dimensions=focus_dimensions,
            custom_topics=custom_topics,
        ),
    ))
    state = graph.states[0]
    state["plan"] = AgentPlan(
        intent="contract_review",
        party_role=None,
        jurisdiction="China",
        review_scope=["other"],
        assumptions=[],
        missing_context=[],
        steps=[{
            "tool": "contract_evidence_search",
            "purpose": "baseline",
            "query": "contract terms",
            "top_k": 3,
        }],
    )
    return state


def test_registry_contains_five_independent_immutable_modes() -> None:
    definitions = DEFAULT_REVIEW_MODE_REGISTRY.list()
    assert {item.mode_id for item in definitions} == set(ReviewMode)
    assert len(definitions) == 5
    with pytest.raises(FrozenInstanceError):
        definitions[0].version = "v2.0"  # type: ignore[misc]
    assert all("saas" not in item.mode_id.value for item in definitions)
    assert all("nda" not in item.mode_id.value for item in definitions)


@pytest.mark.parametrize(
    ("skill_id", "mode", "focus"),
    (
        ("saas_contract_review", ReviewMode.COMPREHENSIVE, ()),
        ("saas_contract_review", ReviewMode.PARTY_A, ()),
        ("saas_contract_review", ReviewMode.PARTY_B, ()),
        ("saas_contract_review", ReviewMode.CLAUSE_FOCUSED, ("liability",)),
        ("nda_review", ReviewMode.COMPREHENSIVE, ()),
        ("nda_review", ReviewMode.PARTY_A, ()),
        ("nda_review", ReviewMode.PARTY_B, ()),
        ("service_agreement_review", ReviewMode.COMPREHENSIVE, ()),
        ("service_agreement_review", ReviewMode.CLAUSE_FOCUSED, ("liability",)),
    ),
)
def test_interaction_matrix_stays_within_skill_scope(
    skill_id: str,
    mode: ReviewMode,
    focus: tuple[str, ...],
) -> None:
    context = _execution_context(skill_id, mode, focus_dimensions=focus)
    base = context.professional_policy
    combined = context.review_execution_policy
    assert base is not None and combined is not None
    assert combined.skill_id == base.skill_id
    assert set(combined.effective_review_dimensions).issubset(base.review_dimensions)
    assert set(combined.effective_risk_taxonomy).issubset(base.risk_taxonomy)
    assert combined.legal_scope == base.legal_retrieval_scope


def test_comprehensive_preserves_all_skill_dimensions() -> None:
    context = _execution_context("saas_contract_review", ReviewMode.COMPREHENSIVE)
    assert context.review_execution_policy is not None
    assert context.professional_policy is not None
    assert (
        context.review_execution_policy.effective_review_dimensions
        == context.professional_policy.review_dimensions
    )
    assert context.review_execution_policy.perspective is ReviewPerspective.NEUTRAL


def test_party_modes_change_reasoning_not_evidence_or_citation() -> None:
    party_a = _runtime_state("saas_contract_review", ReviewMode.PARTY_A)
    party_b = _runtime_state("saas_contract_review", ReviewMode.PARTY_B)
    evidence = EvidenceEntry(
        evidence_id="E1",
        evidence=ContractEvidence(
            document_id="same-contract",
            filename="contract.pdf",
            page=3,
            chunk_index=2,
            quote="乙方责任上限为最近一个月服务费。",
        ),
    )
    legal = LegalEvidenceEntry(
        evidence_id="L1",
        evidence=LegalEvidence(
            article_id="civil-code-509-v1",
            document_id="civil-code",
            document_version="1.0",
            law_name="中华人民共和国民法典",
            article_number="第五百零九条",
            content="当事人应当按照约定全面履行自己的义务。",
            category="contract",
            status="active",
            effective_date="2021-01-01",
            source="official",
            score=1.0,
        ),
    )
    for state in (party_a, party_b):
        state["evidence_pool"] = [evidence]
        state["contract_evidence"] = [evidence]
        state["legal_evidence"] = [legal]
    llm_a = PerspectiveLLM()
    llm_b = PerspectiveLLM()
    result_a = asyncio.run(LegalReasoner(llm_a).reason(party_a))
    result_b = asyncio.run(LegalReasoner(llm_b).reason(party_b))

    assert party_a["evidence_pool"] == party_b["evidence_pool"]
    assert [item.evidence_id for item in party_a["evidence_pool"]] == ["E1"]
    assert build_legal_citation(legal) == build_legal_citation(legal)
    assert result_a["candidate_issues"][0].evidence_ids == ["E1"]
    assert result_b["candidate_issues"][0].evidence_ids == ["E1"]
    assert result_a["candidate_issues"][0].risk != result_b["candidate_issues"][0].risk
    policy_a = party_a["runtime"].review_execution_policy
    policy_b = party_b["runtime"].review_execution_policy
    assert policy_a is not None and policy_b is not None
    assert policy_a.perspective == "party_a"
    assert policy_b.perspective == "party_b"
    assert policy_a.recommendation_focus != policy_b.recommendation_focus


def test_clause_focused_requires_and_restricts_focus() -> None:
    skill = _skill_context("saas_contract_review")
    with pytest.raises(ReviewModeResolutionError) as missing:
        DEFAULT_REVIEW_MODE_RESOLVER.resolve(
            mode_id=ReviewMode.CLAUSE_FOCUSED,
            mode_version="v1.0",
            skill_policy=skill.professional_policy,
        )
    assert missing.value.code is ReviewModeResolutionCode.FOCUS_DIMENSIONS_REQUIRED
    with pytest.raises(ReviewModeResolutionError) as unauthorized:
        DEFAULT_REVIEW_MODE_RESOLVER.resolve(
            mode_id=ReviewMode.CLAUSE_FOCUSED,
            mode_version="v1.0",
            skill_policy=skill.professional_policy,
            focus_dimensions=("confidentiality",),
        )
    assert unauthorized.value.code is ReviewModeResolutionCode.INVALID_FOCUS_DIMENSION

    state = _runtime_state(
        "saas_contract_review",
        ReviewMode.CLAUSE_FOCUSED,
        focus_dimensions=("liability",),
    )
    combined = state["runtime"].review_execution_policy
    assert combined is not None
    assert combined.effective_review_dimensions == ("liability",)
    calls = _planned_calls(state)
    queries = [args["query"] for tool, args in calls if tool == "contract_evidence_search"]
    assert any("责任上限" in query for query in queries)
    assert all("SLA" not in query for query in queries)
    assert all("付款 费用" not in query for query in queries)


@pytest.mark.parametrize("risk_category", ("PAYMENT_RISK", "TERMINATION_RISK"))
def test_clause_focused_reasoner_accepts_authorized_primary_risks(
    risk_category: str,
) -> None:
    state = _runtime_state(
        "service_agreement_review",
        ReviewMode.CLAUSE_FOCUSED,
        focus_dimensions=("payment", "termination"),
    )
    state["evidence_pool"] = [EvidenceEntry(
        evidence_id="E1",
        evidence=ContractEvidence(
            document_id="same-contract",
            filename="service.pdf",
            page=1,
            chunk_index=0,
            quote="付款及终止条款。",
        ),
    )]

    class FocusedLLM:
        def __init__(self) -> None:
            self.messages: list[str] = []

        async def chat_json(self, message: str, **_: Any) -> str:
            self.messages.append(message)
            return json.dumps({"issues": [{
                "clause": "付款或终止条款",
                "risk": "授权范围内风险",
                "severity": "medium",
                "evidence_ids": ["E1"],
                "suggestion": "修订授权范围内条款",
                "risk_category": risk_category,
                "recommendation_focus": "payment_trigger",
            }]}, ensure_ascii=False)

    llm = FocusedLLM()
    result = asyncio.run(LegalReasoner(llm).reason(state))

    assert result["candidate_issues"][0].risk_category == risk_category
    assert "AUTHORIZED PRIMARY RISK DIMENSIONS" in llm.messages[0]


def test_clause_focused_reasoner_rejects_other_relevant_scope_bypass() -> None:
    state = _runtime_state(
        "service_agreement_review",
        ReviewMode.CLAUSE_FOCUSED,
        focus_dimensions=("payment", "termination"),
    )
    state["evidence_pool"] = [EvidenceEntry(
        evidence_id="E1",
        evidence=ContractEvidence(
            document_id="same-contract",
            filename="service.pdf",
            page=1,
            chunk_index=0,
            quote="知识产权归乙方所有。",
        ),
    )]

    class ScopeBypassLLM:
        async def chat_json(self, _message: str, **_: Any) -> str:
            return json.dumps({"issues": [{
                "clause": "知识产权",
                "risk": "知识产权归属风险",
                "severity": "high",
                "evidence_ids": ["E1"],
                "suggestion": "调整知识产权归属",
                "risk_category": "OTHER_RELEVANT_RISK",
                "recommendation_focus": "evidence_remediation",
            }]}, ensure_ascii=False)

    with pytest.raises(AgentReasoningError):
        asyncio.run(LegalReasoner(ScopeBypassLLM()).reason(state))


def test_custom_topics_are_bounded_user_scope_and_cannot_expand_skill() -> None:
    context = _execution_context(
        "saas_contract_review",
        ReviewMode.CUSTOM,
        custom_topics=("数据处理责任", "服务退出后的数据删除"),
    )
    combined = context.review_execution_policy
    base = context.professional_policy
    assert combined is not None and base is not None
    assert set(combined.effective_review_dimensions) == {
        "data_protection", "termination", "data_return_or_deletion",
    }
    assert set(combined.effective_review_dimensions).issubset(base.review_dimensions)
    assert combined.legal_scope == base.legal_retrieval_scope

    with pytest.raises(ReviewModeResolutionError) as missing:
        DEFAULT_REVIEW_MODE_RESOLVER.resolve(
            mode_id=ReviewMode.CUSTOM,
            mode_version="v1.0",
            skill_policy=base,
        )
    assert missing.value.code is ReviewModeResolutionCode.CUSTOM_TOPICS_REQUIRED
    with pytest.raises(ReviewModeResolutionError) as oversized:
        DEFAULT_REVIEW_MODE_RESOLVER.resolve(
            mode_id=ReviewMode.CUSTOM,
            mode_version="v1.0",
            skill_policy=base,
            custom_topics=("x" * 121,),
        )
    assert oversized.value.code is ReviewModeResolutionCode.INVALID_CUSTOM_TOPICS


@pytest.mark.parametrize(
    ("mode_id", "version", "code"),
    (
        ("unknown", "v1.0", ReviewModeResolutionCode.REVIEW_MODE_NOT_FOUND),
        ("party_a", "v9.0", ReviewModeResolutionCode.REVIEW_MODE_VERSION_NOT_FOUND),
    ),
)
def test_unknown_mode_or_version_fails_closed(
    mode_id: str,
    version: str,
    code: ReviewModeResolutionCode,
) -> None:
    with pytest.raises(ReviewModeResolutionError) as error:
        DEFAULT_REVIEW_MODE_RESOLVER.resolve(
            mode_id=mode_id,
            mode_version=version,
            skill_policy=_skill_context("nda_review").professional_policy,
        )
    assert error.value.code is code



def test_inactive_mode_and_custom_topics_on_wrong_mode_fail_closed() -> None:
    base_definition = DEFAULT_REVIEW_MODE_REGISTRY.get(ReviewMode.PARTY_A, "v1.0")
    assert base_definition is not None
    inactive = replace(base_definition, status=ReviewModeStatus.INACTIVE)
    resolver = ReviewModeResolver(ReviewModeRegistry((inactive,)))
    policy = _skill_context("saas_contract_review").professional_policy
    with pytest.raises(ReviewModeResolutionError) as inactive_error:
        resolver.resolve(
            mode_id=ReviewMode.PARTY_A,
            mode_version="v1.0",
            skill_policy=policy,
        )
    assert inactive_error.value.code is ReviewModeResolutionCode.REVIEW_MODE_NOT_ACTIVE

    with pytest.raises(ReviewModeResolutionError) as custom_error:
        DEFAULT_REVIEW_MODE_RESOLVER.resolve(
            mode_id=ReviewMode.COMPREHENSIVE,
            mode_version="v1.0",
            skill_policy=policy,
            custom_topics=("liability",),
        )
    assert custom_error.value.code is ReviewModeResolutionCode.INVALID_CUSTOM_TOPICS


def test_review_policy_has_no_evidence_citation_or_provenance_controls() -> None:
    fields = set(AgentReviewExecutionPolicy.model_fields)
    assert fields.isdisjoint({
        "contract_text",
        "evidence",
        "evidence_ids",
        "evidence_quote",
        "citation",
        "citation_id",
        "legal_evidence",
        "legal_full_text",
        "source_url",
        "content_hash",
        "prompt",
        "raw_model_output",
    })


def test_runtime_context_rejects_review_policy_legal_scope_override() -> None:
    context = _execution_context("saas_contract_review", ReviewMode.PARTY_A)
    assert context.review_execution_policy is not None
    forged = replace(context.review_execution_policy, legal_scope=("forged_law",))
    with pytest.raises(ValueError, match="exceeds Skill policy"):
        replace(context, review_execution_policy=forged)


def test_custom_topic_is_not_logged_as_runtime_metadata(caplog: pytest.LogCaptureFixture) -> None:
    topic = "do not reveal this custom review topic"
    graph = CapturingGraph()
    with caplog.at_level("INFO"):
        asyncio.run(AgentCoreRunner(graph).run(
            user_id=1,
            document_id="same-contract",
            question="Review.",
            execution_context=_execution_context(
                "saas_contract_review",
                ReviewMode.CUSTOM,
                custom_topics=(topic,),
            ),
        ))
    assert topic not in caplog.text
    assert "custom_topic_count=1" in caplog.text


def test_fourteen_case_review_mode_evaluation_passes() -> None:
    root = Path(__file__).resolve().parents[3]
    report = run_review_mode_evaluation(
        root / "evaluation" / "datasets" / "review_modes" / "review_mode_cases.json"
    )
    assert report.cases == 14
    assert report.passed == 14
    assert report.mode_resolution_accuracy == 1.0
    assert report.focus_scope_accuracy == 1.0
    assert report.perspective_accuracy == 1.0
    assert report.unauthorized_scope_rate == 0.0
