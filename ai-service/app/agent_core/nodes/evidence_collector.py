"""Deterministic evidence collection through the Phase 1A ToolRegistry."""

from __future__ import annotations

from typing import Any, Iterable

from pydantic import ValidationError

from app.agent_core.errors import AgentEvidenceError, AgentToolError
from app.agent_core.schemas import (
    EvidenceEntry,
    EvidenceSearchStep,
    MetadataStep,
    ToolExecutionResult,
    evidence_id_for,
)
from app.agent_core.state import AgentState
from app.agent_core.tools.registry import ToolRegistry
from app.agent_core.tracing import NodeTrace, ToolTrace, elapsed_ms, trace_started
from app.schemas.evidence import ContractEvidence
from legal_skills.professional_policy import (
    ProfessionalSkillPolicyError,
    contract_query_for_scope,
)


class EvidenceCollector:
    """Execute planned tools or retry queries and maintain a bounded evidence pool."""

    def __init__(self, tool_registry: ToolRegistry) -> None:
        self._tool_registry = tool_registry

    async def collect(self, state: AgentState) -> dict[str, Any]:
        started_at = trace_started()
        runtime = state["runtime"]
        profile = state["skill_profile"]
        evidence_pool = list(state["evidence_pool"])
        next_sequence = state["next_evidence_seq"]
        tool_call_count = state["tool_call_count"]
        tool_trace = list(state["tool_trace"])
        retry_queries = _unique_non_blank(state["retry_queries"])
        retry_mode = bool(retry_queries)

        calls = _retry_calls(retry_queries) if retry_mode else _planned_calls(state)
        calls_executed = 0
        for tool_name, arguments in calls:
            if tool_call_count >= runtime.max_tool_calls:
                break
            if (
                tool_name == "contract_evidence_search"
                and len(evidence_pool) >= runtime.max_evidence
            ):
                continue

            tool_started_at = trace_started()
            try:
                result = await self._tool_registry.execute(
                    name=tool_name,
                    runtime=runtime,
                    profile=profile,
                    arguments=arguments,
                    tool_calls_used=tool_call_count,
                )
            except AgentToolError as exc:
                raise AgentEvidenceError(
                    f"evidence collector tool failed: {tool_name}"
                ) from exc

            tool_call_count += 1
            calls_executed += 1
            tool_trace.append(
                ToolTrace(
                    tool=tool_name,
                    duration_ms=elapsed_ms(tool_started_at),
                    success=result.success,
                    result_count=result.result_count,
                )
            )
            if tool_name == "contract_evidence_search":
                evidence_pool, next_sequence = _merge_evidence(
                    evidence_pool=evidence_pool,
                    next_sequence=next_sequence,
                    result=result,
                    max_evidence=runtime.max_evidence,
                )

        retry_count = state["retry_count"] + (1 if retry_mode and calls_executed else 0)
        node_trace = [
            *state["node_trace"],
            NodeTrace(
                node="evidence_collector",
                status="success",
                duration_ms=elapsed_ms(started_at),
                summary=(
                    f"tool_calls={calls_executed}, unique_evidence={len(evidence_pool)}, "
                    f"retry_mode={str(retry_mode).lower()}"
                ),
            ),
        ]
        return {
            "evidence_pool": evidence_pool,
            "contract_evidence": evidence_pool,
            "next_evidence_seq": next_sequence,
            "tool_call_count": tool_call_count,
            "retry_count": retry_count,
            "retry_queries": [],
            "tool_trace": tool_trace,
            "node_trace": node_trace,
        }


def evidence_identity(evidence: ContractEvidence) -> tuple[str, str, int | None, int, str]:
    """Use every real ContractEvidence location/text field for deterministic dedupe."""

    return (
        evidence.document_id,
        evidence.filename,
        evidence.page,
        evidence.chunk_index,
        evidence.quote,
    )


def _planned_calls(state: AgentState) -> list[tuple[str, dict[str, Any]]]:
    plan = state["plan"]
    if plan is None:
        raise AgentEvidenceError("evidence collector requires an AgentPlan")

    calls: list[tuple[str, dict[str, Any]]] = []
    seen_queries: set[str] = set()
    for step in plan.steps:
        if isinstance(step, EvidenceSearchStep):
            calls.append((step.tool, {"query": step.query, "top_k": step.top_k}))
            seen_queries.add(step.query.casefold())
        elif isinstance(step, MetadataStep):
            calls.append((step.tool, {}))

    policy = state["runtime"].professional_policy
    review_policy = state["runtime"].review_execution_policy
    contract_scope = (
        review_policy.contract_retrieval_scope
        if review_policy is not None
        else policy.contract_retrieval_scope if policy is not None else ()
    )
    if contract_scope:
        try:
            for scope_id in contract_scope:
                query = contract_query_for_scope(scope_id)
                if query.casefold() in seen_queries:
                    continue
                calls.append(
                    ("contract_evidence_search", {"query": query, "top_k": 3})
                )
                seen_queries.add(query.casefold())
        except ProfessionalSkillPolicyError as exc:
            raise AgentEvidenceError(
                "professional contract retrieval scope is invalid"
            ) from exc
    return calls


def _retry_calls(queries: Iterable[str]) -> list[tuple[str, dict[str, Any]]]:
    return [
        ("contract_evidence_search", {"query": query, "top_k": 5})
        for query in queries
    ]


def _merge_evidence(
    *,
    evidence_pool: list[EvidenceEntry],
    next_sequence: int,
    result: ToolExecutionResult,
    max_evidence: int,
) -> tuple[list[EvidenceEntry], int]:
    raw_evidence = result.data.get("evidence", [])
    if not isinstance(raw_evidence, list):
        raise AgentEvidenceError("evidence search tool returned an invalid evidence list")

    identities = {evidence_identity(entry.evidence) for entry in evidence_pool}
    for raw_item in raw_evidence:
        if len(evidence_pool) >= max_evidence:
            break
        try:
            evidence = ContractEvidence.model_validate(raw_item)
        except ValidationError as exc:
            raise AgentEvidenceError("evidence search tool returned invalid evidence") from exc
        identity = evidence_identity(evidence)
        if identity in identities:
            continue
        evidence_pool.append(
            EvidenceEntry(
                evidence_id=evidence_id_for(next_sequence),
                evidence=evidence,
            )
        )
        identities.add(identity)
        next_sequence += 1
    return evidence_pool, next_sequence


def _unique_non_blank(values: Iterable[str]) -> list[str]:
    unique: list[str] = []
    seen: set[str] = set()
    for value in values:
        normalized = value.strip()
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        unique.append(normalized)
    return unique
