"""Structured, user-isolated contract-review Skill."""
from __future__ import annotations
import re
from typing import Any
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool
from app.rag.retriever import DocumentRetriever
from app.schemas.legal_report import LegalRiskReport
from app.services.llm_service import LLMService
from app.skill.executor import SkillExecutionResult
from app.skill.models import SkillDefinition


class ContractReviewOutputError(RuntimeError):
    pass


class ContractReviewExecutor:
    def __init__(self, retriever: DocumentRetriever, llm_service: LLMService) -> None:
        self._retriever = retriever
        self._llm_service = llm_service

    async def execute(self, definition: SkillDefinition, question: str, context: dict[str, Any]) -> SkillExecutionResult:
        user_id = str(context.get("user_id", "")).strip()
        if not user_id:
            raise ValueError("user_id is required")
        documents = await run_in_threadpool(self._retriever.search, question, user_id, int(context.get("top_k", 5)))
        retrieved = [{"content": item.page_content, "metadata": item.metadata} for item in documents]
        sources = [item["metadata"] for item in retrieved]
        if not retrieved:
            report = create_empty_evidence_report()
        else:
            raw = await self._llm_service.chat(build_contract_review_prompt(definition=definition, question=question, retrieved_documents=retrieved, extra_context=context.get("context")))
            report = parse_legal_risk_report(raw).model_copy(update={"sources": sources})
        return SkillExecutionResult(skill=definition.name, analysis=report, sources=sources, retrieved_documents=retrieved)


def parse_legal_risk_report(raw_response: str) -> LegalRiskReport:
    payload = raw_response.strip()
    match = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", payload, flags=re.DOTALL | re.IGNORECASE)
    if match:
        payload = match.group(1).strip()
    try:
        return LegalRiskReport.model_validate_json(payload)
    except (ValidationError, ValueError) as exc:
        raise ContractReviewOutputError("DeepSeek returned an invalid legal risk report") from exc


def create_empty_evidence_report() -> LegalRiskReport:
    return LegalRiskReport(summary="证据不足：未检索到当前用户的可用合同内容，暂时无法完成风险审查。", risk_level="unknown", issues=[], recommendations=["请上传或补充当前用户可检索的合同正文后重新审查。"], sources=[])


def build_contract_review_prompt(*, definition: SkillDefinition, question: str, retrieved_documents: list[dict[str, Any]], extra_context: Any = None) -> str:
    evidence = "\n\n".join(f"[资料{i}]\n元数据：" + "，".join(f"{k}={v}" for k, v in sorted(item["metadata"].items())) + f"\n内容：{item['content']}" for i, item in enumerate(retrieved_documents, 1))
    return f"""你是中国商事合同审查助手。Skill Definition 是方法而不是合同事实。
【Skill】{definition.name}：{definition.description}
【Skill Workflow】{definition.content}
【用户任务】{question}
【补充上下文】{extra_context or '无'}
【当前用户合同检索证据】{evidence}
只返回一个合法 JSON 对象，不要 Markdown 或额外说明。字段：summary, risk_level, issues, recommendations, sources。
issues 每项必须含 clause, risk, severity, evidence, suggestion。风险等级仅限 low, medium, high, critical, unknown。
严格基于证据，不得虚构；证据不足用 unknown；输出仅供律师复核。"""

