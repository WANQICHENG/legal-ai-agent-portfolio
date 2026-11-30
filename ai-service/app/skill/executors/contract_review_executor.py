"""Structured, user- and document-isolated contract-review Skill."""

from __future__ import annotations

import logging
import re
from functools import lru_cache
from typing import Any

from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from app.agent_core.report_adapter import AgentReportAdapter
from app.agent_core.runner import AgentCoreRunner
from app.core.config import get_settings
from app.rag.embeddings import get_embedding_model
from app.rag.retriever import DocumentRetriever
from app.schemas.evidence import ContractEvidence
from app.schemas.legal_report import LegalRiskIssue, LegalRiskReport
from app.schemas.model_legal_report import ModelLegalRiskReport, ModelRiskIssue
from app.services.llm_service import LLMService
from app.skill.evidence_binding import build_sources
from app.skill.executor import SkillExecutionResult
from app.skill.models import SkillDefinition
from legal_knowledge.retriever import LegalRetriever
from legal_skills.runtime_context import AgentExecutionContext
from legal_knowledge.vector_store import LegalVectorStore

logger = logging.getLogger(__name__)

ALLOWED_RISK_LEVELS = "low, medium, high, critical, unknown"

JSON_OUTPUT_EXAMPLE = """{
  "summary": "合同总体风险摘要",
  "risk_level": "high",
  "issues": [
    {
      "clause": "自动续期条款",
      "risk": "未及时通知可能导致合同自动续期",
      "severity": "high",
      "evidence_ids": ["E2"],
      "suggestion": "明确提前通知期限及终止程序"
    }
  ],
  "recommendations": [
    "建议调整自动续期机制"
  ]
}"""


class ContractReviewOutputError(RuntimeError):
    pass


class ContractReviewScopeError(ValueError):
    """Raised before retrieval when a contract review has no document scope."""


class ContractReviewExecutor:
    def __init__(
        self,
        retriever: DocumentRetriever,
        llm_service: LLMService,
        *,
        agent_core_v2_enabled: bool | None = None,
        agent_core_runner: AgentCoreRunner | None = None,
        legal_retriever: LegalRetriever | None = None,
        report_adapter: AgentReportAdapter | None = None,
    ) -> None:
        self._retriever = retriever
        self._llm_service = llm_service
        self._agent_core_v2_enabled = (
            get_settings().agent_core_v2_enabled
            if agent_core_v2_enabled is None
            else agent_core_v2_enabled
        )
        self._agent_core_runner = agent_core_runner
        self._legal_retriever = legal_retriever
        self._report_adapter = report_adapter or AgentReportAdapter()

    async def execute(
        self,
        definition: SkillDefinition,
        question: str,
        context: dict[str, Any],
    ) -> SkillExecutionResult:
        user_id = str(context.get("user_id", "")).strip()
        if not user_id:
            raise ValueError("user_id is required")
        document_id = str(context.get("document_id", "")).strip()
        if not document_id:
            raise ContractReviewScopeError(
                "document_id is required for contract review"
            )

        execution_context = context.get("execution_context")
        if execution_context is not None and not isinstance(
            execution_context,
            AgentExecutionContext,
        ):
            raise ValueError("execution_context is invalid")

        if self._agent_core_v2_enabled or execution_context is not None:
            return await self._execute_agent_core(
                definition=definition,
                question=question,
                user_id=user_id,
                document_id=document_id,
                execution_context=execution_context,
            )
        return await self._execute_legacy(
            definition=definition,
            question=question,
            context=context,
            user_id=user_id,
            document_id=document_id,
        )

    async def _execute_agent_core(
        self,
        *,
        definition: SkillDefinition,
        question: str,
        user_id: str,
        document_id: str,
        execution_context: AgentExecutionContext | None,
    ) -> SkillExecutionResult:
        runner = self._agent_core_runner or AgentCoreRunner.from_services(
            retriever=self._retriever,
            llm_service=self._llm_service,
            legal_retriever=self._legal_retriever or _default_legal_retriever(),
        )
        run_arguments: dict[str, Any] = {
            "user_id": user_id,
            "document_id": document_id,
            "question": question,
            "skill": definition.name,
        }
        if execution_context is not None:
            run_arguments["execution_context"] = execution_context
        verified = await runner.run(**run_arguments)
        report = self._report_adapter.from_verified(
            verified,
            expected_document_id=document_id,
        )
        retrieved_documents = [
            _evidence_to_retrieved_document(item)
            for item in _report_evidence(report)
        ]
        return SkillExecutionResult(
            skill=definition.name,
            analysis=report,
            sources=report.sources,
            retrieved_documents=retrieved_documents,
        )

    async def _execute_legacy(
        self,
        *,
        definition: SkillDefinition,
        question: str,
        context: dict[str, Any],
        user_id: str,
        document_id: str,
    ) -> SkillExecutionResult:
        evidence = await run_in_threadpool(
            self._retriever.search_evidence,
            question,
            user_id,
            int(context.get("top_k", 5)),
            document_id,
        )
        evidence_map = number_evidence(evidence)
        retrieved_documents = [_evidence_to_retrieved_document(item) for item in evidence]

        if not evidence:
            report = create_empty_evidence_report()
        else:
            raw = await self._llm_service.chat_json(
                build_contract_review_prompt(
                    definition=definition,
                    question=question,
                    evidence_map=evidence_map,
                    extra_context=context.get("extra_context"),
                )
            )
            model_report = parse_model_legal_risk_report(raw)
            report = bind_model_report(model_report, evidence_map)

        return SkillExecutionResult(
            skill=definition.name,
            analysis=report,
            sources=report.sources,
            retrieved_documents=retrieved_documents,
        )


def number_evidence(evidence: list[ContractEvidence]) -> dict[str, ContractEvidence]:
    """Assign execution-local stable IDs in current retrieval order."""
    return {f"E{index}": item for index, item in enumerate(evidence, start=1)}


def resolve_evidence_ids(
    evidence_ids: list[str],
    evidence_map: dict[str, ContractEvidence],
) -> list[ContractEvidence]:
    """Resolve known IDs in order, deduplicate them, and ignore unknown IDs."""
    resolved: list[ContractEvidence] = []
    seen: set[str] = set()
    for evidence_id in evidence_ids:
        if evidence_id in seen:
            continue
        seen.add(evidence_id)
        evidence = evidence_map.get(evidence_id)
        if evidence is not None:
            resolved.append(evidence)
    return resolved


def bind_model_report(
    model_report: ModelLegalRiskReport,
    evidence_map: dict[str, ContractEvidence],
) -> LegalRiskReport:
    """Build the final report using only retriever-owned evidence metadata."""
    issues: list[LegalRiskIssue] = []
    cited_evidence: list[ContractEvidence] = []

    for model_issue in model_report.issues:
        bound_evidence = bind_issue_evidence(model_issue, evidence_map)
        if not bound_evidence:
            continue
        issues.append(
            LegalRiskIssue(
                clause=model_issue.clause,
                risk=model_issue.risk,
                severity=model_issue.severity,
                evidence=bound_evidence,
                suggestion=model_issue.suggestion,
            )
        )
        cited_evidence.extend(bound_evidence)

    if not issues:
        return LegalRiskReport(
            summary="证据不足：模型返回的风险事项未能绑定有效合同证据。",
            risk_level="unknown",
            issues=[],
            recommendations=["请由专业律师结合合同原文复核，或补充可检索的合同内容后重新审查。"],
            sources=[],
        )

    return LegalRiskReport(
        summary=model_report.summary,
        risk_level=model_report.risk_level,
        issues=issues,
        recommendations=model_report.recommendations,
        sources=build_sources(cited_evidence),
    )


def bind_issue_evidence(
    issue: ModelRiskIssue,
    evidence_map: dict[str, ContractEvidence],
) -> list[ContractEvidence]:
    return resolve_evidence_ids(issue.evidence_ids, evidence_map)


def parse_model_legal_risk_report(raw_response: str) -> ModelLegalRiskReport:
    payload = raw_response.strip()
    match = re.fullmatch(
        r"```(?:json)?\s*(.*?)\s*```",
        payload,
        flags=re.DOTALL | re.IGNORECASE,
    )
    if match:
        payload = match.group(1).strip()
    try:
        return ModelLegalRiskReport.model_validate_json(payload)
    except ValidationError as exc:
        failed_fields = [
            {
                "field": ".".join(str(part) for part in error["loc"]) or "$",
                "type": error["type"],
            }
            for error in exc.errors(include_url=False, include_context=False, include_input=False)
        ]
        logger.warning(
            "Contract review JSON validation failed "
            "(validation_error_type=%s, failed_fields=%s, response_length=%d)",
            type(exc).__name__,
            failed_fields,
            len(raw_response),
        )
        raise ContractReviewOutputError(
            "DeepSeek returned an invalid legal risk report"
        ) from exc
    except ValueError as exc:
        logger.warning(
            "Contract review JSON parsing failed "
            "(validation_error_type=%s, response_length=%d)",
            type(exc).__name__,
            len(raw_response),
        )
        raise ContractReviewOutputError(
            "DeepSeek returned an invalid legal risk report"
        ) from exc


def parse_legal_risk_report(raw_response: str) -> ModelLegalRiskReport:
    """Backward-compatible parser name for the typed LLM intermediate report."""
    return parse_model_legal_risk_report(raw_response)


def create_empty_evidence_report() -> LegalRiskReport:
    return LegalRiskReport(
        summary="证据不足：未检索到当前用户当前合同的可用内容，暂时无法完成风险审查。",
        risk_level="unknown",
        issues=[],
        recommendations=["请确认当前合同已成功建立索引后重新审查。"],
        sources=[],
    )


def build_contract_review_prompt(
    *,
    definition: SkillDefinition,
    question: str,
    evidence_map: dict[str, ContractEvidence],
    extra_context: Any = None,
) -> str:
    evidence_context = "\n\n".join(
        _format_prompt_evidence(evidence_id, evidence)
        for evidence_id, evidence in evidence_map.items()
    )
    return f"""你是中国商事合同审查助手。Skill Definition 是方法而不是合同事实。
【Skill】{definition.name}：{definition.description}
【Skill Workflow】{definition.content}
【用户任务】{question}
【补充上下文】{extra_context or '无'}
【当前用户合同检索证据】
{evidence_context}

严格遵守以下证据规则：
1. 只能根据上方提供的编号证据分析，不得捏造合同条款。
2. 每个 issue 必须返回 evidence_ids，且 evidence_ids 必须是字符串数组，只能使用存在的 E 编号，例如 ["E1"]。
3. 禁止创建不存在的证据编号。
4. 禁止输出或生成 document_id、filename、page、chunk_index、quote、sources；这些信息由系统绑定。
5. 证据不足时降低风险判断或明确说明证据不足，不得将无证据推断写成合同事实。

只返回一个合法 JSON 对象，不要 Markdown、代码围栏或额外说明。
JSON 顶层必须且只能包含：summary, risk_level, issues, recommendations。
issues 每项必须且只能包含：clause, risk, severity, evidence_ids, suggestion。
risk_level 和 severity 只能使用以下小写英文枚举：{ALLOWED_RISK_LEVELS}。
禁止使用“高风险”“中风险”“严重”或 HIGH、MEDIUM 等非 Schema 值。

严格遵循以下 JSON 结构示例：
{JSON_OUTPUT_EXAMPLE}

输出仅供律师复核。"""


def _format_prompt_evidence(
    evidence_id: str,
    evidence: ContractEvidence,
) -> str:
    page_label = str(evidence.page) if evidence.page is not None else "无"
    return (
        f"[{evidence_id}]\n"
        f"文件：{evidence.filename}\n"
        f"页码：{page_label}\n"
        f"原文：\n{evidence.quote}"
    )


def _report_evidence(report: LegalRiskReport) -> list[ContractEvidence]:
    evidence: list[ContractEvidence] = []
    seen: set[tuple[str, str, int | None, int, str]] = set()
    for issue in report.issues:
        for item in issue.evidence:
            identity = (
                item.document_id,
                item.filename,
                item.page,
                item.chunk_index,
                item.quote,
            )
            if identity in seen:
                continue
            seen.add(identity)
            evidence.append(item)
    return evidence


def _evidence_to_retrieved_document(evidence: ContractEvidence) -> dict[str, Any]:
    return {
        "content": evidence.quote,
        "metadata": {
            "document_id": evidence.document_id,
            "filename": evidence.filename,
            "page": evidence.page,
            "chunk_index": evidence.chunk_index,
        },
    }


@lru_cache
def _default_legal_retriever() -> LegalRetriever:
    """Build one process-local retriever for the isolated legal_laws store."""

    return LegalRetriever(
        LegalVectorStore(embeddings=get_embedding_model())
    )
