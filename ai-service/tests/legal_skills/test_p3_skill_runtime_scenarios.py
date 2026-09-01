from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import pytest

from app.agent_core.execution_trace import AgentExecutionTraceStore
from app.agent_core.llm_metrics import LLMMetricsStore
from app.agent_core.report_adapter import AgentReportAdapter
from app.agent_core.runner import AgentCoreRunner
from app.agent_core.schemas import VerifiedAgentResult
from app.agent_core.tools.contract_metadata import ContractMetadata
from app.schemas.evidence import ContractEvidence
from legal_knowledge.retriever import LegalArticleResult
from legal_skills.resolver import SkillResolver
from legal_skills.runtime_adapter import SkillRuntimeAdapter
from legal_skills.runtime_context import AgentExecutionContext
from legal_skills.scene_loader import load_skill_definitions
from legal_skills.scene_registry import SkillRegistry


_FIXED_TIME = datetime(2026, 8, 26, 12, 0, tzinfo=timezone.utc)
_CONTENT_HASH = "a" * 64


@dataclass(frozen=True, slots=True)
class Scenario:
    skill_id: str
    filename: str
    question: str
    clause: str
    risk: str
    risk_category: str
    quote: str
    page: int


SCENARIOS = (
    Scenario(
        skill_id="saas_contract_review",
        filename="synthetic_saas_agreement.pdf",
        question="Review payment, liability, and termination risks.",
        clause="Payment and liability",
        risk="Payment timing and liability allocation require revision.",
        risk_category="PAYMENT_RISK",
        quote="Payment is due in 90 days and liability is uncapped.",
        page=2,
    ),
    Scenario(
        skill_id="nda_review",
        filename="synthetic_nda.pdf",
        question="Review confidentiality and intellectual property risks.",
        clause="Confidentiality and intellectual property",
        risk="The confidentiality scope and IP allocation require revision.",
        risk_category="CONFIDENTIALITY_OBLIGATION_RISK",
        quote="Confidential information includes all materials without exceptions.",
        page=3,
    ),
    Scenario(
        skill_id="service_agreement_review",
        filename="synthetic_service_agreement.pdf",
        question="Review breach and termination risks.",
        clause="Breach and termination",
        risk="The breach remedy and termination mechanism require revision.",
        risk_category="TERMINATION_RISK",
        quote="Either party may terminate immediately without a cure period.",
        page=4,
    ),
)


class SequenceLLM:
    def __init__(self, responses: list[dict[str, object]]) -> None:
        self._responses = list(responses)

    async def chat_json(
        self, _: str, *, max_tokens: int = 4096, timeout_seconds: float = 60.0
    ) -> str:
        return json.dumps(self._responses.pop(0))


class FakeRetriever:
    def __init__(self, evidence: ContractEvidence) -> None:
        self.evidence = evidence

    def search_evidence(self, **_: Any) -> list[ContractEvidence]:
        return [self.evidence]


class FakeMetadataProvider:
    def __init__(self, evidence: ContractEvidence) -> None:
        self.evidence = evidence

    def get_metadata(
        self,
        *,
        user_id: str,
        document_id: str,
    ) -> ContractMetadata:
        return ContractMetadata(
            document_id=document_id,
            filename=self.evidence.filename,
            file_type="pdf",
            chunk_count=1,
            available_pages=[self.evidence.page],
        )


class FakeLegalRetriever:
    def search(
        self,
        query: str,
        top_k: int = 5,
        *,
        category: str | None = None,
        status: str | None = None,
        law_scope: tuple[str, ...] = (),
    ) -> list[LegalArticleResult]:
        assert query
        assert top_k == 5
        assert category == "contract"
        assert status == "active"
        return [
            LegalArticleResult(
                article_id="civil-code-509-v1",
                law_name="Civil Code of the PRC",
                article_number="Article 509",
                content="The parties shall fully perform their agreed obligations.",
                score=0.95,
                metadata={
                    "article_id": "civil-code-509-v1",
                    "document_id": "civil-code-contract",
                    "category": "contract",
                    "status": "active",
                    "effective_date": "2021-01-01",
                    "source": "official-source-snapshot",
                    "source_url": "https://example.gov.cn/civil-code",
                    "version": "1.0",
                    "content_hash": _CONTENT_HASH,
                },
            )
        ]


def _registry() -> SkillRegistry:
    registry = SkillRegistry()
    for definition in load_skill_definitions():
        registry.register(definition)
    return registry


def _execution_context(skill_id: str) -> AgentExecutionContext:
    skill_context = SkillResolver(
        _registry(),
        now_factory=lambda: _FIXED_TIME,
    ).resolve(skill_id, "v1.0")
    return SkillRuntimeAdapter(
        request_id_factory=lambda: f"p3-6-{skill_id}",
        now_factory=lambda: _FIXED_TIME,
        workflow_version="v1",
    ).adapt(skill_context)


def _planner_response() -> dict[str, object]:
    return {
        "intent": "contract_review",
        "party_role": None,
        "jurisdiction": "China",
        "review_scope": ["payment"],
        "assumptions": [],
        "missing_context": [],
        "steps": [
            {
                "tool": "contract_evidence_search",
                "purpose": "Find relevant contract terms",
                "query": "relevant risk terms",
                "top_k": 5,
            }
        ],
    }


def _reasoner_response(scenario: Scenario) -> dict[str, object]:
    return {
        "issues": [
            {
                "clause": scenario.clause,
                "risk": scenario.risk,
                "severity": "medium",
                "evidence_ids": ["E1"],
                "legal_evidence_ids": ["L1"],
                "requires_legal_evidence": True,
                "suggestion": "Clarify the clause and allocate obligations expressly.",
                "risk_category": scenario.risk_category,
            }
        ]
    }


def _verifier_response() -> dict[str, object]:
    return {
        "candidate_id": "R1",
        "status": "supported",
        "supported_evidence_ids": ["E1"],
        "supported_legal_evidence_ids": ["L1"],
        "reason_code": "supported_by_contract_and_law",
        "retry_queries": [],
    }


def _runner_for(
    scenario: Scenario,
    *,
    run_id: str,
) -> AgentCoreRunner:
    evidence = ContractEvidence(
        document_id=f"doc-{scenario.skill_id}",
        filename=scenario.filename,
        page=scenario.page,
        chunk_index=0,
        quote=scenario.quote,
    )
    metrics = LLMMetricsStore()
    traces = AgentExecutionTraceStore(llm_metrics_store=metrics)
    return AgentCoreRunner.from_services(
        retriever=FakeRetriever(evidence),  # type: ignore[arg-type]
        llm_service=SequenceLLM(
            [
                _planner_response(),
                _reasoner_response(scenario),
                _verifier_response(),
            ]
        ),  # type: ignore[arg-type]
        legal_retriever=FakeLegalRetriever(),  # type: ignore[arg-type]
        metadata_provider=FakeMetadataProvider(evidence),
        run_id_factory=lambda: run_id,
        execution_trace_store=traces,
        llm_metrics_store=metrics,
    )


async def _execute(
    scenario: Scenario,
    execution_context: AgentExecutionContext | None,
) -> tuple[AgentCoreRunner, VerifiedAgentResult]:
    runner = _runner_for(
        scenario,
        run_id=f"baseline-{scenario.skill_id}",
    )
    result = await runner.run(
        user_id=1,
        document_id=f"doc-{scenario.skill_id}",
        question=scenario.question,
        execution_context=execution_context,
    )
    return runner, result


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda item: item.skill_id)
def test_scene_skill_metadata_preserves_full_agent_result(
    scenario: Scenario,
    caplog: pytest.LogCaptureFixture,
) -> None:
    baseline_runner, baseline = asyncio.run(_execute(scenario, None))
    context = _execution_context(scenario.skill_id)

    with caplog.at_level("INFO"):
        injected_runner, injected = asyncio.run(_execute(scenario, context))

    assert injected.model_dump() == baseline.model_dump()
    assert len(injected.issues) == 1
    issue = injected.issues[0]
    assert issue.evidence_ids == ["E1"]
    assert issue.evidence[0].document_id == f"doc-{scenario.skill_id}"
    assert issue.evidence[0].filename == scenario.filename
    assert issue.evidence[0].page == scenario.page
    assert issue.evidence[0].chunk_index == 0
    assert issue.evidence[0].quote == scenario.quote
    assert issue.evidence_binding.contract_citations == ["E1"]
    assert issue.evidence_binding.legal_citations == ["L1"]
    assert issue.legal_citations[0].citation_id == "LC1"
    assert issue.legal_citations[0].article_id == "civil-code-509-v1"
    assert issue.legal_citations[0].version == "1.0"
    assert issue.legal_citations[0].source_url == (
        "https://example.gov.cn/civil-code"
    )
    assert issue.legal_citations[0].content_hash == _CONTENT_HASH

    baseline_report = AgentReportAdapter().from_verified(
        baseline,
        expected_document_id=f"doc-{scenario.skill_id}",
    )
    injected_report = AgentReportAdapter().from_verified(
        injected,
        expected_document_id=f"doc-{scenario.skill_id}",
    )
    assert injected_report.model_dump() == baseline_report.model_dump()
    assert [source["type"] for source in injected_report.sources] == [
        "contract",
        "legal",
    ]
    assert "content" not in injected_report.sources[1]

    trace = injected_runner.get_execution_trace(context.request_id)
    assert trace is not None
    assert trace.status == "success"
    assert {
        "planner",
        "skill_selection",
        "skill_execution",
        "legal_reasoner",
        "verifier",
    }.issubset({node.node_name for node in trace.nodes})
    assert injected_runner.get_run_metrics(context.request_id).total_llm_calls == 3
    assert baseline_runner.get_execution_trace(
        f"baseline-{scenario.skill_id}"
    ) is not None

    messages = "\n".join(caplog.messages)
    assert context.skill_context_id in messages
    assert context.skill_id in messages
    assert context.skill_version in messages
    for forbidden in (
        scenario.question,
        scenario.quote,
        "prompt-content",
        "model-output",
        "api-key-value",
        "jwt-value",
    ):
        assert forbidden not in messages


@pytest.mark.parametrize(
    ("skill_id", "expected"),
    [
        ("saas_contract_review", "saas_contract_review:v1.0"),
        ("nda_review", "nda_review:v1.0"),
        ("service_agreement_review", "service_agreement_review:v1.0"),
    ],
)
def test_evaluation_case_can_bind_scene_skill_version(
    skill_id: str,
    expected: str,
) -> None:
    context = _execution_context(skill_id)
    gold_case = {
        "case_id": f"{skill_id}-validation",
        "skill_id": context.skill_id,
        "skill_version": context.skill_version,
    }

    assert f"{gold_case['skill_id']}:{gold_case['skill_version']}" == expected
