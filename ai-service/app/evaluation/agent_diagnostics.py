"""Eval-only Agent Core state diagnostics for PAYMENT_001 failure analysis."""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path
from time import perf_counter
from typing import Any, Literal, Protocol
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from app.agent_core.graph import build_agent_core_graph
from app.agent_core.nodes.evidence_collector import EvidenceCollector
from app.agent_core.nodes.legal_reasoner import LegalReasoner
from app.agent_core.nodes.planner import Planner
from app.agent_core.nodes.verifier import SemanticVerifier
from app.agent_core.profiles import COMMERCIAL_LEGAL_REVIEW_PROFILE
from app.agent_core.report_adapter import AgentReportAdapter
from app.agent_core.runner import (
    AGENT_CORE_MAX_EVIDENCE,
    AGENT_CORE_MAX_RETRIES,
    AGENT_CORE_MAX_TOOL_CALLS,
)
from app.agent_core.schemas import (
    AgentPlan,
    AgentRunMode,
    AgentRuntimeContext,
    CandidateRiskIssue,
    EvidenceEntry,
    EvidenceSearchStep,
    IssueVerification,
    ReviewDimension,
    VerificationStatus,
    VerifiedAgentResult,
)
from app.agent_core.state import AgentState, create_agent_state
from app.agent_core.tools.contract_evidence_search import ContractEvidenceSearchTool
from app.agent_core.tools.contract_metadata import (
    ContractMetadataTool,
    MetadataProvider,
    VectorStoreMetadataProvider,
)
from app.agent_core.tools.registry import ToolRegistry
from app.agent_core.tracing import NodeTrace, ToolTrace
from app.evaluation.matcher import match_evidence, match_risks, normalize_quote
from app.evaluation.schemas import EvidenceMatchKind, EvalCase, GoldRisk
from app.rag.retriever import DocumentRetriever
from app.schemas.legal_report import LegalRiskReport
from app.services.llm_service import LLMService

PAYMENT_RISK_ID = "PAYMENT_001"
PAYMENT_TERMS = ("付款", "支付", "账期", "发票", "payment", "90日", "九十日")
DETERMINISTIC_REJECTION_CODES = frozenset(
    {
        "candidate_evidence_ids_empty",
        "candidate_severity_invalid",
        "candidate_evidence_id_not_found",
        "evidence_wrong_document",
        "evidence_filename_empty",
        "evidence_quote_empty",
        "evidence_page_invalid",
        "evidence_chunk_index_invalid",
    }
)




class DiagnosticScopeError(ValueError):
    """Raised when an observable graph state leaves the trusted Eval scope."""


class FailureStage(StrEnum):
    PLANNER_MISS = "PLANNER_MISS"
    COLLECTOR_MISS = "COLLECTOR_MISS"
    REASONER_MISS = "REASONER_MISS"
    REASONER_EVIDENCE_MISBIND = "REASONER_EVIDENCE_MISBIND"
    VERIFIER_REJECT = "VERIFIER_REJECT"
    ADAPTER_LOSS = "ADAPTER_LOSS"
    NO_FAILURE = "NO_FAILURE"
    UNKNOWN = "UNKNOWN"


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PlannerDiagnostic(StrictModel):
    plan: AgentPlan | None
    payment_covered: bool | None
    relevant_terms: list[str]
    initial_search_queries: list[str]


class CollectorDiagnostic(StrictModel):
    evidence_pool: list[EvidenceEntry]
    payment_evidence_found: bool
    payment_evidence_ids: list[str]
    payment_evidence_match_kinds: dict[str, EvidenceMatchKind]
    payment_found_initial: bool | None
    payment_found_after_retry: bool | None


class ReasonerDiagnostic(StrictModel):
    candidates: list[CandidateRiskIssue]
    payment_candidate_found: bool
    payment_candidate_ids: list[str]
    payment_candidate_evidence_ids: dict[str, list[str]]
    payment_candidate_uses_gold_evidence: bool


class VerifierCandidateDiagnostic(StrictModel):
    candidate_id: str
    decision: IssueVerification | None
    deterministic_gate_status: Literal["passed", "rejected", "unknown"]
    semantic_status: VerificationStatus | None


class VerifierDiagnostic(StrictModel):
    payment_candidates: list[VerifierCandidateDiagnostic]
    retry_requested_in_final_state: bool | None
    final_retry_queries: list[str]


class FinalDiagnostic(StrictModel):
    verified_result: VerifiedAgentResult
    legal_risk_report: LegalRiskReport
    verified_payment_issue_found: bool
    report_payment_issue_found: bool


class PaymentDiagnosticSignals(StrictModel):
    planner_payment_covered: bool | None
    collector_payment_evidence_found: bool | None
    reasoner_payment_candidate_found: bool | None
    reasoner_payment_candidate_uses_gold_evidence: bool | None
    verifier_payment_supported: bool | None
    final_verified_payment_issue_found: bool | None
    final_report_payment_issue_found: bool | None


class AgentDiagnosticResult(StrictModel):
    case_id: str
    run_id: str
    document_id: str
    planner: PlannerDiagnostic
    collector: CollectorDiagnostic
    reasoner: ReasonerDiagnostic
    verifier: VerifierDiagnostic
    final_result: FinalDiagnostic
    node_trace: list[NodeTrace]
    tool_trace: list[ToolTrace]
    tool_argument_observability: Literal["plan_initial_queries_only"]
    retry_round_observability: Literal["final_state_only"]
    retry_count: int = Field(ge=0)
    tool_call_count: int = Field(ge=0)
    duration_ms: float = Field(ge=0)
    payment_failure_stage: FailureStage


class DiagnosticGraph(Protocol):
    async def ainvoke(self, input: AgentState) -> dict[str, Any]: ...


class AgentDiagnosticRunner:
    """Invoke the real graph and serialize only existing structured state."""

    def __init__(
        self,
        graph: DiagnosticGraph,
        *,
        report_adapter: AgentReportAdapter | None = None,
    ) -> None:
        self._graph = graph
        self._report_adapter = report_adapter or AgentReportAdapter()

    @classmethod
    def from_services(
        cls,
        *,
        retriever: DocumentRetriever,
        llm_service: LLMService,
        metadata_provider: MetadataProvider | None = None,
    ) -> AgentDiagnosticRunner:
        provider = metadata_provider or VectorStoreMetadataProvider(
            retriever.vector_store
        )
        registry = ToolRegistry()
        registry.register(ContractEvidenceSearchTool(retriever))
        registry.register(ContractMetadataTool(provider))
        graph = build_agent_core_graph(
            planner=Planner(llm_service),
            evidence_collector=EvidenceCollector(registry),
            legal_reasoner=LegalReasoner(llm_service),
            verifier=SemanticVerifier(llm_service),
        )
        return cls(graph)

    async def run(self, case: EvalCase) -> AgentDiagnosticResult:
        payment_gold = payment_gold_risk(case)
        runtime = AgentRuntimeContext(
            run_id=str(uuid4()),
            user_id=case.user_id,
            document_id=case.document.document_id,
            skill=case.skill,
            mode=AgentRunMode.BATCH_REVIEW,
            max_retries=AGENT_CORE_MAX_RETRIES,
            max_tool_calls=AGENT_CORE_MAX_TOOL_CALLS,
            max_evidence=AGENT_CORE_MAX_EVIDENCE,
        )
        initial_state = create_agent_state(
            runtime=runtime,
            question=case.question,
            skill_profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
        )
        started = perf_counter()
        state = await self._graph.ainvoke(initial_state)
        duration_ms = (perf_counter() - started) * 1000
        validate_diagnostic_scope(case, state)

        plan = state.get("plan")
        if plan is not None and not isinstance(plan, AgentPlan):
            plan = AgentPlan.model_validate(plan)
        evidence_pool = [
            item if isinstance(item, EvidenceEntry) else EvidenceEntry.model_validate(item)
            for item in state.get("evidence_pool", [])
        ]
        candidates = [
            item
            if isinstance(item, CandidateRiskIssue)
            else CandidateRiskIssue.model_validate(item)
            for item in state.get("candidate_issues", [])
        ]
        verified = state.get("final_result")
        if not isinstance(verified, VerifiedAgentResult):
            raise ValueError("diagnostic graph returned no VerifiedAgentResult")
        report = self._report_adapter.from_verified(
            verified,
            expected_document_id=case.document.document_id,
        )

        planner = build_planner_diagnostic(plan)
        collector = build_collector_diagnostic(
            evidence_pool,
            payment_gold,
            retry_count=int(state.get("retry_count", 0)),
        )
        reasoner = build_reasoner_diagnostic(
            candidates,
            payment_gold,
            collector.payment_evidence_ids,
        )
        verification = state.get("verification")
        decisions = list(verification.issues) if verification is not None else []
        verifier = build_verifier_diagnostic(
            reasoner.payment_candidate_ids,
            decisions,
            final_retry_queries=(
                list(verification.retry_queries) if verification is not None else []
            ),
        )
        final = build_final_diagnostic(
            case,
            payment_gold,
            verified,
            report,
            reasoner.payment_candidate_ids,
        )
        payment_decisions = [
            item.decision
            for item in verifier.payment_candidates
            if item.decision is not None
        ]
        verifier_supported = (
            any(
                decision.status is VerificationStatus.SUPPORTED
                and bool(
                    set(decision.supported_evidence_ids)
                    & set(collector.payment_evidence_ids)
                )
                for decision in payment_decisions
            )
            if payment_decisions
            else None
        )
        signals = PaymentDiagnosticSignals(
            planner_payment_covered=planner.payment_covered,
            collector_payment_evidence_found=collector.payment_evidence_found,
            reasoner_payment_candidate_found=reasoner.payment_candidate_found,
            reasoner_payment_candidate_uses_gold_evidence=(
                reasoner.payment_candidate_uses_gold_evidence
            ),
            verifier_payment_supported=verifier_supported,
            final_verified_payment_issue_found=final.verified_payment_issue_found,
            final_report_payment_issue_found=final.report_payment_issue_found,
        )
        return AgentDiagnosticResult(
            case_id=case.case_id,
            run_id=runtime.run_id,
            document_id=runtime.document_id,
            planner=planner,
            collector=collector,
            reasoner=reasoner,
            verifier=verifier,
            final_result=final,
            node_trace=list(state.get("node_trace", [])),
            tool_trace=list(state.get("tool_trace", [])),
            tool_argument_observability="plan_initial_queries_only",
            retry_round_observability="final_state_only",
            retry_count=int(state.get("retry_count", 0)),
            tool_call_count=int(state.get("tool_call_count", 0)),
            duration_ms=duration_ms,
            payment_failure_stage=classify_payment_failure(signals),
        )


def payment_gold_risk(case: EvalCase) -> GoldRisk:
    for risk in case.expected_risks:
        if risk.risk_id == PAYMENT_RISK_ID:
            return risk
    raise ValueError(f"Eval Case has no {PAYMENT_RISK_ID} Gold Risk")


def build_planner_diagnostic(plan: AgentPlan | None) -> PlannerDiagnostic:
    if plan is None:
        return PlannerDiagnostic(
            plan=None,
            payment_covered=None,
            relevant_terms=[],
            initial_search_queries=[],
        )
    search_steps = [step for step in plan.steps if isinstance(step, EvidenceSearchStep)]
    searchable = " ".join(
        [item.value for item in plan.review_scope]
        + [text for step in search_steps for text in (step.purpose, step.query)]
    )
    relevant_terms = [term for term in PAYMENT_TERMS if _contains(searchable, term)]
    covered = ReviewDimension.PAYMENT in plan.review_scope or bool(relevant_terms)
    return PlannerDiagnostic(
        plan=plan,
        payment_covered=covered,
        relevant_terms=relevant_terms,
        initial_search_queries=[step.query for step in search_steps],
    )


def build_collector_diagnostic(
    evidence_pool: list[EvidenceEntry],
    payment_gold: GoldRisk,
    *,
    retry_count: int,
) -> CollectorDiagnostic:
    matches: dict[str, EvidenceMatchKind] = {}
    for entry in evidence_pool:
        for expected in payment_gold.expected_evidence:
            kind = match_evidence(entry.evidence, expected)
            if kind is not None:
                matches[entry.evidence_id] = kind
                break
    found = bool(matches)
    if retry_count == 0:
        found_initial: bool | None = found
        found_after_retry: bool | None = False
    elif not found:
        found_initial = False
        found_after_retry = False
    else:
        found_initial = None
        found_after_retry = None
    return CollectorDiagnostic(
        evidence_pool=evidence_pool,
        payment_evidence_found=found,
        payment_evidence_ids=list(matches),
        payment_evidence_match_kinds=matches,
        payment_found_initial=found_initial,
        payment_found_after_retry=found_after_retry,
    )


def build_reasoner_diagnostic(
    candidates: list[CandidateRiskIssue],
    payment_gold: GoldRisk,
    payment_evidence_ids: list[str],
) -> ReasonerDiagnostic:
    payment_candidates = [
        candidate for candidate in candidates if candidate_covers_gold(candidate, payment_gold)
    ]
    gold_ids = set(payment_evidence_ids)
    return ReasonerDiagnostic(
        candidates=candidates,
        payment_candidate_found=bool(payment_candidates),
        payment_candidate_ids=[candidate.candidate_id for candidate in payment_candidates],
        payment_candidate_evidence_ids={
            candidate.candidate_id: list(candidate.evidence_ids)
            for candidate in payment_candidates
        },
        payment_candidate_uses_gold_evidence=any(
            bool(set(candidate.evidence_ids) & gold_ids)
            for candidate in payment_candidates
        ),
    )


def candidate_covers_gold(candidate: CandidateRiskIssue, gold: GoldRisk) -> bool:
    risk_matches = _contains_any(candidate.risk, gold.match_rules.risk_any_keywords)
    clause_matches = _contains_any(
        candidate.clause, gold.match_rules.clause_any_keywords
    )
    if gold.match_rules.risk_any_keywords and not risk_matches:
        return False
    if gold.match_rules.clause_any_keywords and not clause_matches:
        return False
    return True


def build_verifier_diagnostic(
    payment_candidate_ids: list[str],
    decisions: list[IssueVerification],
    *,
    final_retry_queries: list[str],
) -> VerifierDiagnostic:
    decisions_by_id = {decision.candidate_id: decision for decision in decisions}
    diagnostics: list[VerifierCandidateDiagnostic] = []
    for candidate_id in payment_candidate_ids:
        decision = decisions_by_id.get(candidate_id)
        if decision is None:
            diagnostics.append(
                VerifierCandidateDiagnostic(
                    candidate_id=candidate_id,
                    decision=None,
                    deterministic_gate_status="unknown",
                    semantic_status=None,
                )
            )
            continue
        deterministic_rejection = decision.reason_code in DETERMINISTIC_REJECTION_CODES
        diagnostics.append(
            VerifierCandidateDiagnostic(
                candidate_id=candidate_id,
                decision=decision,
                deterministic_gate_status=(
                    "rejected" if deterministic_rejection else "passed"
                ),
                semantic_status=(None if deterministic_rejection else decision.status),
            )
        )
    return VerifierDiagnostic(
        payment_candidates=diagnostics,
        retry_requested_in_final_state=(
            bool(final_retry_queries) if decisions else None
        ),
        final_retry_queries=final_retry_queries,
    )


def build_final_diagnostic(
    case: EvalCase,
    payment_gold: GoldRisk,
    verified: VerifiedAgentResult,
    report: LegalRiskReport,
    payment_candidate_ids: list[str],
) -> FinalDiagnostic:
    candidate_ids = set(payment_candidate_ids)
    verified_payment = any(
        issue.candidate_id in candidate_ids
        and any(
            match_evidence(evidence, expected) is not None
            for evidence in issue.evidence
            for expected in payment_gold.expected_evidence
        )
        for issue in verified.issues
    )
    report_payment = any(
        match.gold_risk_id == PAYMENT_RISK_ID
        for match in match_risks(case, report.issues)
    )
    return FinalDiagnostic(
        verified_result=verified,
        legal_risk_report=report,
        verified_payment_issue_found=verified_payment,
        report_payment_issue_found=report_payment,
    )


def classify_payment_failure(signals: PaymentDiagnosticSignals) -> FailureStage:
    if signals.final_report_payment_issue_found is True:
        return FailureStage.NO_FAILURE
    if (
        signals.final_verified_payment_issue_found is True
        and signals.final_report_payment_issue_found is False
    ):
        return FailureStage.ADAPTER_LOSS
    if (
        signals.reasoner_payment_candidate_found is True
        and signals.reasoner_payment_candidate_uses_gold_evidence is True
        and signals.final_verified_payment_issue_found is False
    ):
        if signals.verifier_payment_supported is None:
            return FailureStage.UNKNOWN
        return FailureStage.VERIFIER_REJECT
    if (
        signals.reasoner_payment_candidate_found is True
        and signals.reasoner_payment_candidate_uses_gold_evidence is False
    ):
        return FailureStage.REASONER_EVIDENCE_MISBIND
    if (
        signals.collector_payment_evidence_found is True
        and signals.reasoner_payment_candidate_found is False
    ):
        return FailureStage.REASONER_MISS
    if (
        signals.planner_payment_covered is True
        and signals.collector_payment_evidence_found is False
    ):
        return FailureStage.COLLECTOR_MISS
    if (
        signals.planner_payment_covered is False
        and signals.collector_payment_evidence_found is False
        and signals.reasoner_payment_candidate_found is False
    ):
        return FailureStage.PLANNER_MISS
    return FailureStage.UNKNOWN


def validate_diagnostic_scope(case: EvalCase, state: dict[str, Any]) -> None:
    runtime = state.get("runtime")
    if not isinstance(runtime, AgentRuntimeContext):
        raise DiagnosticScopeError("diagnostic result has no trusted runtime")
    if runtime.user_id != case.user_id:
        raise DiagnosticScopeError("diagnostic runtime user scope changed")
    if runtime.document_id != case.document.document_id:
        raise DiagnosticScopeError("diagnostic runtime document scope changed")
    for raw_entry in state.get("evidence_pool", []):
        entry = (
            raw_entry
            if isinstance(raw_entry, EvidenceEntry)
            else EvidenceEntry.model_validate(raw_entry)
        )
        if entry.evidence.document_id != case.document.document_id:
            raise DiagnosticScopeError("diagnostic evidence left document scope")


def render_payment_diagnostic(result: AgentDiagnosticResult) -> str:
    evidence_ids = ", ".join(result.collector.payment_evidence_ids) or "NONE"
    candidate_ids = ", ".join(result.reasoner.payment_candidate_ids) or "NONE"
    return "\n".join(
        [
            "PAYMENT_001 Failure Analysis",
            "",
            f"Run ID:                           {result.run_id}",
            f"Planner payment coverage:          {_answer(result.planner.payment_covered)}",
            f"Payment evidence collected:        {_answer(result.collector.payment_evidence_found)}",
            f"Payment evidence ID:               {evidence_ids}",
            f"Payment candidate generated:       {_answer(result.reasoner.payment_candidate_found)}",
            f"Payment candidate ID:              {candidate_ids}",
            f"Candidate uses Gold evidence:      {_answer(result.reasoner.payment_candidate_uses_gold_evidence)}",
            f"Final verified payment issue:      {_answer(result.final_result.verified_payment_issue_found)}",
            f"Final report payment issue:        {_answer(result.final_result.report_payment_issue_found)}",
            "",
            f"Failure stage: {result.payment_failure_stage.value}",
            f"Duration: {result.duration_ms / 1000:.2f}s",
            f"Retries: {result.retry_count}",
            f"Tool calls: {result.tool_call_count}",
        ]
    )


def write_diagnostic_json(result: AgentDiagnosticResult, path: str | Path) -> None:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(result.model_dump_json(indent=2), encoding="utf-8")


def _answer(value: bool | None) -> str:
    if value is None:
        return "UNKNOWN"
    return "YES" if value else "NO"


def _contains(text: str, term: str) -> bool:
    return normalize_quote(term).casefold() in normalize_quote(text).casefold()


def _contains_any(text: str, terms: list[str]) -> bool:
    return any(_contains(text, term) for term in terms)
