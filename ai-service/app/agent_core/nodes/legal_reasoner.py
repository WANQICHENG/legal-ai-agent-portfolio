"""Evidence-bounded structured legal risk candidate generation."""

from __future__ import annotations

import json
import logging
from typing import Any, Protocol

from pydantic import ValidationError

from app.agent_core.errors import AgentReasoningError
from app.agent_core.schemas import CandidateRiskIssue, ModelCandidateAnalysis
from app.agent_core.state import AgentState
from app.agent_core.tracing import NodeTrace, elapsed_ms, observe_llm_node, trace_started

logger = logging.getLogger(__name__)


class ReasonerLLM(Protocol):
    async def chat_json(self, message: str) -> str: ...


class LegalReasoner:
    def __init__(self, llm_service: ReasonerLLM) -> None:
        self._llm_service = llm_service

    async def reason(self, state: AgentState) -> dict[str, Any]:
        started_at = trace_started()
        evidence_pool = state["evidence_pool"]
        if not evidence_pool:
            return {
                "candidate_issues": [],
                "node_trace": [
                    *state["node_trace"],
                    NodeTrace(
                        node="legal_reasoner",
                        status="success",
                        duration_ms=elapsed_ms(started_at),
                        summary="candidate_count=0, empty_evidence_guard=true",
                    ),
                ],
            }

        plan = state["plan"]
        if plan is None:
            raise AgentReasoningError("legal reasoner requires an AgentPlan")

        prompt = _build_reasoner_prompt(state)
        try:
            observation = observe_llm_node(
                logger,
                node="legal_reasoner",
                run_id=state["runtime"].run_id,
            )
            try:
                raw = await self._llm_service.chat_json(prompt)
            except Exception as exc:
                observation.failure(exc)
                raise
            observation.success()
            model_analysis = ModelCandidateAnalysis.model_validate_json(raw)
        except (ValidationError, ValueError, TypeError) as exc:
            raise AgentReasoningError(
                "legal reasoner returned invalid structured candidates"
            ) from exc

        candidates = [
            CandidateRiskIssue(
                candidate_id=f"R{index}",
                clause=issue.clause,
                risk=issue.risk,
                severity=issue.severity,
                evidence_ids=issue.evidence_ids,
                legal_evidence_ids=issue.legal_evidence_ids,
                requires_legal_evidence=issue.requires_legal_evidence,
                suggestion=issue.suggestion,
            )
            for index, issue in enumerate(model_analysis.issues, start=1)
        ]
        return {
            "candidate_issues": candidates,
            "node_trace": [
                *state["node_trace"],
                NodeTrace(
                    node="legal_reasoner",
                    status="success",
                    duration_ms=elapsed_ms(started_at),
                    summary=f"candidate_count={len(candidates)}",
                ),
            ],
        }


def _build_reasoner_prompt(state: AgentState) -> str:
    plan = state["plan"]
    assert plan is not None
    evidence_text = "\n\n".join(
        _format_evidence(entry.evidence_id, entry.evidence.page, entry.evidence.quote)
        for entry in state["evidence_pool"]
    )
    legal_evidence_text = "\n\n".join(
        (
            f"{entry.evidence_id}\n"
            f"{entry.evidence.law_name} {entry.evidence.article_number}\n"
            f"{entry.evidence.content}"
        )
        for entry in state["legal_evidence"]
    )
    if not legal_evidence_text:
        legal_evidence_text = "无已检索并核验的法律 Evidence。"
    schema = ModelCandidateAnalysis.model_json_schema()
    return (
        "你是合同证据约束下的风险候选生成器，不是最终报告生成器。\n"
        "只能依据下方当前合同 Evidence 分析合同事实；法律结论只能依据下方 Legal Evidence，"
        "不得使用模型记忆中的法律条文、法条编号、司法解释、案例或监管规则作为已验证依据，"
        "也不得伪造法律 Citation。\n"
        "每个候选必须通过 evidence_ids 引用存在的 E 编号。涉及法律规定、法条或责任依据时，"
        "requires_legal_evidence 必须为 true，并通过 legal_evidence_ids 引用存在的 L 编号；"
        "没有 Legal Evidence 时不得生成确定法律结论。不得输出 candidate_id、user_id、"
        "document_id、filename、page、quote 或其他证据元数据。\n"
        "如果证据不能支持合同事实，不要生成该候选。只返回 JSON 对象。\n"
        f"用户任务：{state['question']}\n"
        f"审查维度：{[item.value for item in plan.review_scope]}\n"
        f"已声明假设：{plan.assumptions}\n"
        f"Skill 规则：{state['skill_profile'].reasoner_instructions}\n"
        f"合同 Evidence：\n{evidence_text}\n"
        f"Legal Evidence Context：\n{legal_evidence_text}\n"
        "输出必须符合以下 JSON Schema：\n"
        f"{json.dumps(schema, ensure_ascii=False)}"
    )


def _format_evidence(evidence_id: str, page: int | None, quote: str) -> str:
    page_label = f"Page {page}" if page is not None else "Page unavailable"
    return f"{evidence_id}\n[{page_label}]\n{quote}"
