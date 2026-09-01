"""Validation-only ASGI wrapper that records content-free runtime facts."""

from __future__ import annotations

import json
import hashlib
import os
from pathlib import Path
import re
from threading import Lock
from typing import Any

from app.agent_core.runner import AgentCoreRunner
from app.api.agent_skill import get_skill_execution_service
from app.api.chat import get_llm_service
from app.api.document import get_vector_store
from app.api.rag_chat import get_retriever
from app.main import app
from app.observability.llm_failure_diagnostics import diagnose_llm_failure
from app.skill.executors.contract_review_executor import (
    ContractReviewExecutor,
    _default_legal_retriever,
)


TRACE_PATH = Path(os.environ.get("P3_10_TRACE_PATH", "/tmp/p3_10_runtime_trace.jsonl"))
_WRITE_LOCK = Lock()

_DIMENSION_MARKERS = {
    "payment": ("payment", "fee", "付款", "费用", "支付", "逾期"),
    "sla": ("sla", "service level", "availability", "服务水平", "可用性"),
    "liability": ("liability", "责任", "赔偿", "损失"),
    "termination": ("terminate", "termination", "终止", "解除", "退出"),
    "data_protection": ("data", "数据", "个人信息"),
    "definition_of_confidential_information": (
        "confidential information", "保密信息", "机密信息", "定义",
    ),
    "permitted_use": ("permitted use", "允许使用", "使用范围"),
    "permitted_disclosure": ("permitted disclosure", "允许披露", "披露"),
    "duration": ("duration", "期限", "期间"),
    "return_or_destruction": ("return", "destruction", "返还", "销毁"),
    "intellectual_property": (
        "intellectual property", "知识产权", "ip", "权利归属",
    ),
}

_PERSPECTIVE_MARKERS = {
    "party_a": {
        "customer_protection": ("甲方", "客户", "采购方", "委托方"),
        "vendor_liability_limit": ("责任上限", "责任限制", "上限过低", "乙方责任"),
        "availability_protection": ("sla", "服务水平", "可用性", "服务中断"),
        "exit_protection": ("终止", "解除", "退出"),
        "data_responsibility": ("数据", "个人信息"),
    },
    "party_b": {
        "provider_exposure": ("乙方", "供应商", "服务商", "提供方"),
        "unlimited_liability": ("无限责任", "责任例外", "间接损失", "责任暴露"),
        "operational_burden": ("履约负担", "运营", "服务水平", "sla", "可用性"),
        "indemnity_exposure": ("赔偿", "补偿"),
        "termination_imbalance": ("终止", "解除", "单方"),
    },
}


class _CapturingRunner:
    def __init__(self, delegate: AgentCoreRunner) -> None:
        self._delegate = delegate

    async def run(self, **arguments: Any):
        execution_context = arguments.get("execution_context")
        run_id = execution_context.request_id
        try:
            verified = await self._delegate.run(**arguments)
        except BaseException as exc:
            diagnostic = diagnose_llm_failure(exc)
            _append_record(
                _base_record(arguments, execution_context)
                | {
                    "status": "failed",
                    "error_category": _error_category(self._delegate, run_id),
                    "error_type": type(exc).__name__,
                    "failure_diagnostic": {
                        "exception_class": diagnostic.exception_class,
                        "root_cause_class": diagnostic.root_cause_class,
                        "safe_category": diagnostic.safe_category,
                        "validation_error_count": diagnostic.validation_error_count,
                        "field_paths": list(diagnostic.field_paths),
                        "error_codes": list(diagnostic.error_codes),
                        "http_status": diagnostic.http_status,
                        "response_envelope": (
                            diagnostic.response_envelope.to_safe_dict()
                            if diagnostic.response_envelope is not None
                            else None
                        ),
                        "structured_output": (
                            diagnostic.structured_output.to_safe_dict()
                            if diagnostic.structured_output is not None
                            else None
                        ),
                    },
                    "trace": _trace_payload(self._delegate, run_id),
                    "llm_node_metrics": _safe_llm_node_metrics(
                        self._delegate, run_id
                    ),
                }
            )
            raise

        _append_record(
            _base_record(arguments, execution_context)
            | {
                "status": "success",
                "verified_issue_count": len(verified.issues),
                "output_fingerprint": hashlib.sha256(
                    verified.model_dump_json().encode("utf-8")
                ).hexdigest(),
                "issues": [_safe_issue_payload(issue) for issue in verified.issues],
                "trace": _trace_payload(self._delegate, run_id),
                "metrics": self._delegate.get_run_metrics(
                    run_id
                ).to_evaluation_payload(),
                "llm_node_metrics": _safe_llm_node_metrics(
                    self._delegate, run_id
                ),
            }
        )
        return verified


class _ValidationSkillExecutor:
    async def execute(
        self,
        definition: Any,
        question: str,
        context: dict[str, Any],
    ):
        retriever = get_retriever(get_vector_store())
        llm_service = get_llm_service()
        runner = AgentCoreRunner.from_services(
            retriever=retriever,
            llm_service=llm_service,
            legal_retriever=_default_legal_retriever(),
        )
        handler = ContractReviewExecutor(
            retriever=retriever,
            llm_service=llm_service,
            agent_core_v2_enabled=True,
            agent_core_runner=_CapturingRunner(runner),  # type: ignore[arg-type]
            legal_retriever=_default_legal_retriever(),
        )
        return await handler.execute(definition, question, context)


def _safe_issue_payload(issue: Any) -> dict[str, Any]:
    searchable = " ".join((issue.clause, issue.risk, issue.suggestion)).lower()
    return {
        "candidate_id": issue.candidate_id,
        "severity": issue.severity,
        "evidence_ids": list(issue.evidence_ids),
        "risk_category": issue.risk_category,
        "requires_legal_evidence": issue.requires_legal_evidence,
        "dimension_markers": sorted(
            name
            for name, keywords in _DIMENSION_MARKERS.items()
            if any(keyword.lower() in searchable for keyword in keywords)
        ),
        "perspective_markers": {
            perspective: sorted(
                marker
                for marker, keywords in markers.items()
                if any(keyword.lower() in searchable for keyword in keywords)
            )
            for perspective, markers in _PERSPECTIVE_MARKERS.items()
        },
        "asserts_legal_claim": issue.requires_legal_evidence,
        "evidence": [
            {
                "document_id": evidence.document_id,
                "filename": evidence.filename,
                "page": evidence.page,
                "chunk_index": evidence.chunk_index,
            }
            for evidence in issue.evidence
        ],
        "legal_citation_ids": [
            citation.citation_id for citation in issue.legal_citations
        ],
        "legal_citations": [
            {
                "citation_id": citation.citation_id,
                "evidence_id": citation.evidence_id,
                "article_id": citation.article_id,
                "law_name": citation.law_name,
                "article_number": citation.article_number,
                "status": citation.status,
                "version": citation.version,
                "source_url": citation.source_url,
                "content_hash": citation.content_hash,
            }
            for citation in issue.legal_citations
        ],
    }


def _base_record(arguments: dict[str, Any], execution_context: Any) -> dict[str, Any]:
    professional = execution_context.professional_policy
    review = execution_context.review_execution_policy
    return {
        "run_id": execution_context.request_id,
        "document_id": arguments["document_id"],
        "skill_id": execution_context.skill_id,
        "skill_version": execution_context.skill_version,
        "professional_policy_version": professional.policy_version,
        "review_mode": review.review_mode.value,
        "review_mode_version": review.review_mode_version,
        "perspective": review.perspective.value,
        "effective_review_dimensions": list(review.effective_review_dimensions),
    }


def _trace_payload(runner: AgentCoreRunner, run_id: str) -> dict[str, Any] | None:
    trace = runner.get_execution_trace(run_id)
    if trace is None:
        return None
    return {
        "status": trace.status,
        "duration_ms": trace.duration_ms,
        "nodes": [
            {
                "node": node.node_name,
                "status": node.status,
                "duration_ms": node.duration_ms,
                "error_category": node.error_category,
            }
            for node in trace.nodes
        ],
    }


def _safe_llm_node_metrics(
    runner: AgentCoreRunner,
    run_id: str,
) -> list[dict[str, Any]]:
    return [
        {
            "node": metric.node_name,
            "success": metric.success,
            "duration_ms": metric.duration_ms,
            "input_tokens": metric.input_tokens,
            "output_tokens": metric.output_tokens,
            "total_tokens": metric.total_tokens,
            "configured_max_output_tokens": (
                metric.configured_max_output_tokens
            ),
            "finish_reason": metric.finish_reason,
            "output_budget_utilization": metric.output_budget_utilization,
            "configured_timeout_ms": metric.configured_timeout_ms,
            "timeout_stage": metric.timeout_stage,
            "timeout_type": metric.timeout_type,
            "error_category": metric.error_category,
        }
        for metric in runner.get_run_metrics(run_id).node_metrics
    ]


def _error_category(runner: AgentCoreRunner, run_id: str) -> str:
    trace = runner.get_execution_trace(run_id)
    if trace is None:
        return "UNKNOWN"
    failed = next((item for item in reversed(trace.nodes) if item.status == "failed"), None)
    return failed.error_category if failed and failed.error_category else "UNKNOWN"


def _append_record(payload: dict[str, Any]) -> None:
    TRACE_PATH.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n"
    with _WRITE_LOCK:
        descriptor = os.open(
            TRACE_PATH,
            os.O_APPEND | os.O_CREAT | os.O_WRONLY,
            0o600,
        )
        try:
            os.write(descriptor, line.encode("utf-8"))
        finally:
            os.close(descriptor)


app.dependency_overrides[get_skill_execution_service] = _ValidationSkillExecutor
