from __future__ import annotations

import asyncio
import json
from dataclasses import FrozenInstanceError
from pathlib import Path
import sys
from typing import Any

import pytest

_REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
if str(_REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPOSITORY_ROOT))

from app.agent_core.errors import AgentReasoningError
from app.agent_core.nodes.evidence_collector import _planned_calls
from app.agent_core.nodes.legal_reasoner import LegalReasoner
from app.agent_core.nodes.legal_retrieval import LegalRetrievalNode
from app.agent_core.runner import AgentCoreRunner
from app.agent_core.schemas import AgentPlan, EvidenceEntry, VerifiedAgentResult
from app.schemas.evidence import ContractEvidence
from evaluation.scene_skill_behavior_eval import run_scene_skill_behavior_evaluation
from legal_skills.professional_policy import (
    DEFAULT_PROFESSIONAL_POLICY_REGISTRY,
    ProfessionalSkillPolicyError,
)
from legal_skills.resolver import SkillResolver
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


class RecordingLegalRetriever:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def search(
        self,
        query: str,
        top_k: int = 5,
        *,
        category: str | None = None,
        status: str | None = None,
        law_scope: tuple[str, ...] = (),
    ) -> list[Any]:
        self.calls.append({
            "query": query,
            "top_k": top_k,
            "category": category,
            "status": status,
            "law_scope": law_scope,
        })
        return []


class StaticLLM:
    def __init__(self, response: dict[str, object]) -> None:
        self.response = response
        self.messages: list[str] = []

    async def chat_json(
        self, message: str, *, max_tokens: int = 4096, timeout_seconds: float = 60.0
    ) -> str:
        self.messages.append(message)
        return json.dumps(self.response, ensure_ascii=False)


def _registry() -> SkillRegistry:
    registry = SkillRegistry()
    for definition in load_skill_definitions():
        registry.register(definition)
    return registry


def _execution_context(skill_id: str):
    context = SkillResolver(_registry()).resolve(skill_id, "v1.0")
    return SkillRuntimeAdapter(
        request_id_factory=lambda: f"p3-7-{skill_id}",
    ).adapt(context)


def _runtime_state(skill_id: str) -> dict[str, Any]:
    graph = CapturingGraph()
    runner = AgentCoreRunner(graph)
    asyncio.run(runner.run(
        user_id=1,
        document_id="same-contract",
        question="Review the same contract.",
        execution_context=_execution_context(skill_id),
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
            "purpose": "baseline request",
            "query": "contract terms",
            "top_k": 3,
        }],
    )
    return state


def test_three_registered_policies_are_deterministic_and_distinct() -> None:
    saas = DEFAULT_PROFESSIONAL_POLICY_REGISTRY.get("saas_contract_review", "v1.0")
    nda = DEFAULT_PROFESSIONAL_POLICY_REGISTRY.get("nda_review", "v1.0")
    service = DEFAULT_PROFESSIONAL_POLICY_REGISTRY.get("service_agreement_review", "v1.0")

    assert len({saas, nda, service}) == 3
    assert {"sla", "data_protection"}.issubset(saas.review_dimensions)
    assert {"definition_of_confidential_information", "permitted_disclosure"}.issubset(nda.review_dimensions)
    assert "sla" not in nda.review_dimensions
    assert {"delivery", "acceptance"}.issubset(service.review_dimensions)
    assert saas.legal_retrieval_scope != nda.legal_retrieval_scope
    assert nda.legal_retrieval_scope != service.legal_retrieval_scope
    with pytest.raises(FrozenInstanceError):
        saas.policy_version = "2.0"  # type: ignore[misc]


def test_unknown_policy_version_fails_closed() -> None:
    with pytest.raises(ProfessionalSkillPolicyError, match="NOT_FOUND"):
        DEFAULT_PROFESSIONAL_POLICY_REGISTRY.get("saas_contract_review", "v9.0")


def test_runtime_policy_changes_contract_and_legal_retrieval_scope() -> None:
    saas_state = _runtime_state("saas_contract_review")
    nda_state = _runtime_state("nda_review")
    service_state = _runtime_state("service_agreement_review")

    policies = [state["runtime"].professional_policy for state in (saas_state, nda_state, service_state)]
    assert all(policy is not None for policy in policies)
    assert len({policy.review_dimensions for policy in policies if policy}) == 3
    assert len({policy.risk_taxonomy for policy in policies if policy}) == 3

    contract_queries = [
        tuple(call[1]["query"] for call in _planned_calls(state) if call[0] == "contract_evidence_search")
        for state in (saas_state, nda_state, service_state)
    ]
    assert len(set(contract_queries)) == 3
    assert any("SLA" in query for query in contract_queries[0])
    assert any("保密信息" in query for query in contract_queries[1])
    assert any("验收标准" in query for query in contract_queries[2])

    law_scopes = []
    for state in (saas_state, nda_state, service_state):
        retriever = RecordingLegalRetriever()
        asyncio.run(LegalRetrievalNode(retriever).retrieve(state))
        law_scopes.append(retriever.calls[0]["law_scope"])
    assert len(set(law_scopes)) == 3
    assert "中华人民共和国数据安全法" in law_scopes[0]
    assert "中华人民共和国数据安全法" not in law_scopes[1]
    assert law_scopes[2] == ("中华人民共和国民法典",)


def test_reasoner_enforces_taxonomy_and_recommendation_policy() -> None:
    state = _runtime_state("nda_review")
    state["evidence_pool"] = [EvidenceEntry(
        evidence_id="E1",
        evidence=ContractEvidence(
            document_id="same-contract",
            filename="contract.pdf",
            page=1,
            chunk_index=0,
            quote="保密信息定义包括双方披露的全部资料。",
        ),
    )]
    llm = StaticLLM({"issues": [{
        "clause": "保密信息定义",
        "risk": "定义缺少必要例外",
        "severity": "medium",
        "evidence_ids": ["E1"],
        "suggestion": "增加定义例外",
        "risk_category": "SLA_RISK",
        "recommendation_focus": "sla_clarity",
    }]})

    with pytest.raises(AgentReasoningError):
        asyncio.run(LegalReasoner(llm).reason(state))
    assert "授权风险分类" in llm.messages[0]
    assert "permitted_disclosure" in llm.messages[0]


def test_other_relevant_risk_is_preserved_without_taxonomy_expansion() -> None:
    state = _runtime_state("nda_review")
    state["evidence_pool"] = [EvidenceEntry(
        evidence_id="E1",
        evidence=ContractEvidence(
            document_id="same-contract",
            filename="contract.pdf",
            page=1,
            chunk_index=0,
            quote="合同包含一项明显但未分类的高额义务。",
        ),
    )]
    llm = StaticLLM({"issues": [{
        "clause": "其他义务",
        "risk": "存在明显高额义务",
        "severity": "high",
        "evidence_ids": ["E1"],
        "suggestion": "基于原文进一步核验并修订",
        "risk_category": "OTHER_RELEVANT_RISK",
        "recommendation_focus": "evidence_remediation",
    }]})

    update = asyncio.run(LegalReasoner(llm).reason(state))
    assert update["candidate_issues"][0].risk_category == "OTHER_RELEVANT_RISK"


def test_policy_contains_no_evidence_citation_or_sensitive_content() -> None:
    payload = json.dumps(
        [policy.to_dict() for policy in DEFAULT_PROFESSIONAL_POLICY_REGISTRY.list()],
        ensure_ascii=False,
    ).casefold()
    for forbidden in (
        "contract_text", "evidence_quote", "legal_full_text", "prompt",
        "raw_model_output", "jwt", "token", "password", "user_id",
        "article_number", "citation_id",
    ):
        assert forbidden not in payload


def test_nine_case_scene_behavior_evaluation_passes() -> None:
    root = Path(__file__).resolve().parents[3]
    report = run_scene_skill_behavior_evaluation(
        root / "evaluation" / "datasets" / "scene_skills" / "scene_skill_behavior.json"
    )
    assert report.cases == 9
    assert report.passed == 9
    assert report.configuration_accuracy == 1.0
