"""Deterministic evidence gate, semantic verification, and safe finalization."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any, Protocol, get_args

from pydantic import ValidationError

from app.agent_core.citation_builder import build_legal_citations
from app.agent_core.errors import AgentVerificationError
from app.agent_core.llm_metrics import _accepts_keyword
from app.agent_core.schemas import (
    CandidateRiskIssue,
    EvidenceEntry,
    IssueVerification,
    LegalEvidenceEntry,
    RiskEvidenceBinding,
    VerificationResult,
    VerificationStatus,
    VerifiedAgentResult,
    VerifiedRiskIssue,
)
from app.agent_core.state import AgentState
from app.agent_core.tracing import NodeTrace, elapsed_ms, observe_llm_node, trace_started
from app.schemas.legal_report import RiskLevel

VALID_RISK_LEVELS = set(get_args(RiskLevel))
logger = logging.getLogger(__name__)


class VerifierLLM(Protocol):
    async def chat_json(self, message: str) -> str: ...


@dataclass(frozen=True)
class DeterministicGateResult:
    candidate: CandidateRiskIssue | None
    rejection: IssueVerification | None


class DeterministicEvidenceGate:
    """Reject structurally unsupported candidates before any verifier LLM call."""

    def check(self, candidate: CandidateRiskIssue, state: AgentState) -> DeterministicGateResult:
        evidence_ids = _unique_non_blank(candidate.evidence_ids)
        if not evidence_ids:
            return self._reject(candidate, "candidate_evidence_ids_empty")
        if candidate.severity not in VALID_RISK_LEVELS:
            return self._reject(candidate, "candidate_severity_invalid")

        review_policy = state["runtime"].review_execution_policy
        if (
            review_policy is not None
            and review_policy.review_mode == "clause_focused"
            and candidate.risk_category not in review_policy.effective_risk_taxonomy
        ):
            return self._reject(candidate, "candidate_outside_focused_scope")

        evidence_map = {entry.evidence_id: entry for entry in state["evidence_pool"]}
        for evidence_id in evidence_ids:
            entry = evidence_map.get(evidence_id)
            if entry is None:
                return self._reject(candidate, "candidate_evidence_id_not_found")
            reason_code = _invalid_evidence_reason(entry, state["runtime"].document_id)
            if reason_code is not None:
                return self._reject(candidate, reason_code)

        legal_evidence_ids = _unique_non_blank(candidate.legal_evidence_ids)
        if _requires_legal_support(candidate) and not legal_evidence_ids:
            return self._legal_insufficient(candidate)
        legal_evidence_map = {
            entry.evidence_id: entry for entry in state["legal_evidence"]
        }
        if any(evidence_id not in legal_evidence_map for evidence_id in legal_evidence_ids):
            return self._reject(candidate, "candidate_legal_evidence_id_not_found")

        return DeterministicGateResult(
            candidate=candidate.model_copy(
                update={
                    "evidence_ids": evidence_ids,
                    "legal_evidence_ids": legal_evidence_ids,
                }
            ),
            rejection=None,
        )

    @staticmethod
    def _reject(candidate: CandidateRiskIssue, reason_code: str) -> DeterministicGateResult:
        return DeterministicGateResult(
            candidate=None,
            rejection=IssueVerification(
                candidate_id=candidate.candidate_id,
                status=VerificationStatus.UNSUPPORTED,
                supported_evidence_ids=[],
                reason_code=reason_code,
                retry_queries=[],
            ),
        )

    @staticmethod
    def _legal_insufficient(candidate: CandidateRiskIssue) -> DeterministicGateResult:
        return DeterministicGateResult(
            candidate=None,
            rejection=IssueVerification(
                candidate_id=candidate.candidate_id,
                status=VerificationStatus.NEEDS_MORE_EVIDENCE,
                supported_evidence_ids=[],
                supported_legal_evidence_ids=[],
                reason_code="legal_evidence_insufficient",
                retry_queries=[],
            ),
        )


class SemanticVerifier:
    def __init__(
        self,
        llm_service: VerifierLLM,
        gate: DeterministicEvidenceGate | None = None,
    ) -> None:
        self._llm_service = llm_service
        self._gate = gate or DeterministicEvidenceGate()

    async def verify(self, state: AgentState) -> dict[str, Any]:
        started_at = trace_started()
        decisions: list[IssueVerification] = []
        candidates_by_id: dict[str, CandidateRiskIssue] = {}

        for raw_candidate in state["candidate_issues"]:
            gate_result = self._gate.check(raw_candidate, state)
            if gate_result.rejection is not None:
                decisions.append(gate_result.rejection)
                continue

            candidate = gate_result.candidate
            assert candidate is not None
            candidates_by_id[candidate.candidate_id] = candidate
            decision = await self._verify_candidate(candidate, state)
            decisions.append(_enforce_semantic_decision(decision, candidate, state))

        verification = _build_verification_result(decisions)
        final_result, verified_issue_ids = _finalize_verified_result(
            verification=verification,
            candidates_by_id=candidates_by_id,
            evidence_pool=state["evidence_pool"],
            legal_evidence_pool=state["legal_evidence"],
            document_id=state["runtime"].document_id,
        )
        return {
            "verification": verification,
            "retry_queries": verification.retry_queries,
            "verified_issue_ids": verified_issue_ids,
            "final_result": final_result,
            "node_trace": [
                *state["node_trace"],
                NodeTrace(
                    node="verifier",
                    status="success",
                    duration_ms=elapsed_ms(started_at),
                    summary=(
                        f"supported={verification.supported_count}, "
                        f"unsupported={verification.unsupported_count}, "
                        f"needs_more_evidence={verification.needs_more_evidence_count}, "
                        f"retry={str(bool(verification.retry_queries)).lower()}"
                    ),
                ),
            ],
        }

    async def _verify_candidate(
        self,
        candidate: CandidateRiskIssue,
        state: AgentState,
    ) -> IssueVerification:
        prompt = _build_verifier_prompt(candidate, state)
        try:
            observation = observe_llm_node(
                logger,
                node="semantic_verifier",
                run_id=state["runtime"].run_id,
            )
            try:
                # Keep the decision prompt/gates unchanged; reserve the JSON budget
                # for the decision instead of provider-side thinking output.
                kwargs: dict[str, Any] = {}
                if _accepts_keyword(self._llm_service.chat_json, "thinking_mode"):
                    kwargs["thinking_mode"] = "disabled"
                raw = await self._llm_service.chat_json(prompt, **kwargs)
            except Exception as exc:
                observation.failure(exc)
                raise
            observation.success()
            return IssueVerification.model_validate_json(raw)
        except (ValidationError, ValueError, TypeError) as exc:
            raise AgentVerificationError(
                "semantic verifier returned an invalid structured decision"
            ) from exc


def _invalid_evidence_reason(entry: EvidenceEntry, document_id: str) -> str | None:
    evidence = entry.evidence
    if evidence.document_id != document_id:
        return "evidence_wrong_document"
    if not evidence.filename.strip():
        return "evidence_filename_empty"
    if not evidence.quote.strip():
        return "evidence_quote_empty"
    if evidence.page is not None and evidence.page <= 0:
        return "evidence_page_invalid"
    if evidence.chunk_index < 0:
        return "evidence_chunk_index_invalid"
    return None


def _enforce_semantic_decision(
    decision: IssueVerification,
    candidate: CandidateRiskIssue,
    state: AgentState,
) -> IssueVerification:
    if decision.candidate_id != candidate.candidate_id:
        return _semantic_rejection(candidate, "semantic_candidate_id_mismatch")

    supported_ids = _unique_non_blank(decision.supported_evidence_ids)
    supported_legal_ids = _unique_non_blank(decision.supported_legal_evidence_ids)
    allowed_ids = set(candidate.evidence_ids)
    allowed_legal_ids = set(candidate.legal_evidence_ids)
    evidence_map = {entry.evidence_id: entry for entry in state["evidence_pool"]}
    legal_evidence_map = {
        entry.evidence_id: entry for entry in state["legal_evidence"]
    }
    if any(evidence_id not in allowed_ids for evidence_id in supported_ids):
        return _semantic_rejection(candidate, "semantic_evidence_outside_candidate")
    if any(evidence_id not in evidence_map for evidence_id in supported_ids):
        return _semantic_rejection(candidate, "semantic_evidence_id_not_found")
    if any(
        _invalid_evidence_reason(evidence_map[evidence_id], state["runtime"].document_id)
        is not None
        for evidence_id in supported_ids
    ):
        return _semantic_rejection(candidate, "semantic_evidence_scope_invalid")
    if any(evidence_id not in allowed_legal_ids for evidence_id in supported_legal_ids):
        return _semantic_rejection(candidate, "semantic_legal_evidence_outside_candidate")
    if any(evidence_id not in legal_evidence_map for evidence_id in supported_legal_ids):
        return _semantic_rejection(candidate, "semantic_legal_evidence_id_not_found")

    if decision.status is VerificationStatus.SUPPORTED:
        if not supported_ids:
            return _semantic_rejection(candidate, "semantic_supported_evidence_empty")
        if _requires_legal_support(candidate) and not supported_legal_ids:
            return _semantic_legal_insufficient(candidate)
        return decision.model_copy(
            update={
                "supported_evidence_ids": supported_ids,
                "supported_legal_evidence_ids": supported_legal_ids,
                "retry_queries": [],
            }
        )
    if decision.status is VerificationStatus.NEEDS_MORE_EVIDENCE:
        return decision.model_copy(
            update={
                "supported_evidence_ids": supported_ids,
                "supported_legal_evidence_ids": supported_legal_ids,
                "retry_queries": _unique_non_blank(decision.retry_queries),
            }
        )
    return decision.model_copy(
        update={
            "supported_evidence_ids": [],
            "supported_legal_evidence_ids": [],
            "retry_queries": [],
        }
    )


def _semantic_legal_insufficient(
    candidate: CandidateRiskIssue,
) -> IssueVerification:
    return IssueVerification(
        candidate_id=candidate.candidate_id,
        status=VerificationStatus.NEEDS_MORE_EVIDENCE,
        supported_evidence_ids=[],
        supported_legal_evidence_ids=[],
        reason_code="legal_evidence_insufficient",
        retry_queries=[],
    )


def _semantic_rejection(
    candidate: CandidateRiskIssue,
    reason_code: str,
) -> IssueVerification:
    return IssueVerification(
        candidate_id=candidate.candidate_id,
        status=VerificationStatus.UNSUPPORTED,
        supported_evidence_ids=[],
        reason_code=reason_code,
        retry_queries=[],
    )


def _build_verification_result(
    decisions: list[IssueVerification],
) -> VerificationResult:
    supported_count = sum(
        decision.status is VerificationStatus.SUPPORTED for decision in decisions
    )
    unsupported_count = sum(
        decision.status is VerificationStatus.UNSUPPORTED for decision in decisions
    )
    needs_more_count = sum(
        decision.status is VerificationStatus.NEEDS_MORE_EVIDENCE
        for decision in decisions
    )
    retry_queries = _unique_non_blank(
        query
        for decision in decisions
        if decision.status is VerificationStatus.NEEDS_MORE_EVIDENCE
        for query in decision.retry_queries
    )
    return VerificationResult(
        issues=decisions,
        requires_more_evidence=needs_more_count > 0,
        retry_queries=retry_queries,
        supported_count=supported_count,
        unsupported_count=unsupported_count,
        needs_more_evidence_count=needs_more_count,
    )


def _finalize_verified_result(
    *,
    verification: VerificationResult,
    candidates_by_id: dict[str, CandidateRiskIssue],
    evidence_pool: list[EvidenceEntry],
    legal_evidence_pool: list[LegalEvidenceEntry],
    document_id: str,
) -> tuple[VerifiedAgentResult, list[str]]:
    evidence_map = {entry.evidence_id: entry for entry in evidence_pool}
    legal_evidence_map = {
        entry.evidence_id: entry for entry in legal_evidence_pool
    }
    issues: list[VerifiedRiskIssue] = []
    verified_issue_ids: list[str] = []
    for decision in verification.issues:
        if decision.status is not VerificationStatus.SUPPORTED:
            continue
        candidate = candidates_by_id.get(decision.candidate_id)
        if candidate is None:
            continue
        evidence = [
            evidence_map[evidence_id].evidence
            for evidence_id in decision.supported_evidence_ids
            if evidence_id in evidence_map
            and _invalid_evidence_reason(evidence_map[evidence_id], document_id) is None
        ]
        if not evidence:
            continue
        legal_entries = [
            legal_evidence_map[evidence_id]
            for evidence_id in decision.supported_legal_evidence_ids
            if evidence_id in legal_evidence_map
        ]
        legal_evidence = [entry.evidence for entry in legal_entries]
        legal_citations = build_legal_citations(legal_entries)
        if _requires_legal_support(candidate) and not legal_citations:
            continue
        issues.append(
            VerifiedRiskIssue(
                candidate_id=candidate.candidate_id,
                clause=candidate.clause,
                risk=candidate.risk,
                severity=candidate.severity,
                evidence_ids=decision.supported_evidence_ids,
                evidence=evidence,
                legal_evidence=legal_evidence,
                legal_citations=legal_citations,
                evidence_binding=RiskEvidenceBinding(
                    contract_citations=decision.supported_evidence_ids,
                    legal_citations=decision.supported_legal_evidence_ids,
                ),
                suggestion=candidate.suggestion,
                risk_category=candidate.risk_category,
                requires_legal_evidence=_requires_legal_support(candidate),
            )
        )
        verified_issue_ids.append(candidate.candidate_id)

    return (
        VerifiedAgentResult(
            summary=f"识别到 {len(issues)} 项经证据验证的合同风险。",
            issues=issues,
        ),
        verified_issue_ids,
    )


def _build_verifier_prompt(candidate: CandidateRiskIssue, state: AgentState) -> str:
    evidence_map = {entry.evidence_id: entry.evidence for entry in state["evidence_pool"]}
    evidence_text = "\n\n".join(
        f"{evidence_id}\n{evidence_map[evidence_id].quote}"
        for evidence_id in candidate.evidence_ids
    )
    legal_evidence_map = {
        entry.evidence_id: entry.evidence for entry in state["legal_evidence"]
    }
    legal_evidence_text = "\n\n".join(
        f"{evidence_id}\n{legal_evidence_map[evidence_id].law_name} "
        f"{legal_evidence_map[evidence_id].article_number}\n"
        f"{legal_evidence_map[evidence_id].content}"
        for evidence_id in candidate.legal_evidence_ids
    ) or "无 Legal Evidence。"
    schema = IssueVerification.model_json_schema()
    return (
        "你是合同风险证据支持性验证器。只判断给定 Evidence 是否支持 Candidate Claim。\n"
        "不得重写风险、生成新风险、补充法律依据或输出长篇推理。\n"
        "status 只能是 supported、needs_more_evidence、unsupported。"
        "supported_evidence_ids 只能使用候选已引用的 E 编号；"
        "supported_legal_evidence_ids 只能使用候选已引用的 L 编号。"
        "涉及法律规定、法条或责任依据时必须有受支持的 Legal Evidence，否则返回 evidence insufficient。"
        "只返回 JSON。\n"
        f"验证规则：{state['skill_profile'].verifier_policy}\n"
        f"Candidate ID：{candidate.candidate_id}\n"
        f"条款：{candidate.clause}\n风险：{candidate.risk}\n"
        f"Evidence：\n{evidence_text}\n"
        f"Legal Evidence：\n{legal_evidence_text}\n"
        "输出必须符合以下 JSON Schema：\n"
        f"{json.dumps(schema, ensure_ascii=False)}"
    )


def _requires_legal_support(candidate: CandidateRiskIssue) -> bool:
    if candidate.requires_legal_evidence:
        return True
    text = f"{candidate.risk} {candidate.suggestion}"
    legal_markers = (
        "法律规定",
        "法律依据",
        "法条",
        "民法典",
        "司法解释",
        "依法",
        "责任依据",
        "合法性",
        "是否合法",
        "不合法",
    )
    return any(marker in text for marker in legal_markers)


def _unique_non_blank(values: Any) -> list[str]:
    unique: list[str] = []
    seen: set[str] = set()
    for value in values:
        normalized = str(value).strip()
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        unique.append(normalized)
    return unique
