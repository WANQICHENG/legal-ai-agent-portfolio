"""Explicit real-Chroma/DeepSeek Agent Core E2E; never imported by pytest."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
from time import perf_counter

from app.agent_core.report_adapter import AgentReportAdapter
from app.agent_core.runner import AgentCoreRunner
from app.core.config import get_settings
from app.rag.embeddings import get_embedding_model
from app.rag.retriever import DocumentRetriever
from app.rag.vector_store import ChromaVectorStore
from app.services.llm_service import LLMService


class CountingLLMService:
    """Count node calls while delegating to the project's single LLMService."""

    def __init__(self, delegate: LLMService) -> None:
        self._delegate = delegate
        self.planner_calls = 0
        self.reasoner_calls = 0
        self.verifier_calls = 0

    async def chat_json(self, message: str) -> str:
        if message.startswith("你是合同审查执行计划器"):
            self.planner_calls += 1
        elif message.startswith("你是合同证据约束下的风险候选生成器"):
            self.reasoner_calls += 1
        elif message.startswith("你是合同风险证据支持性验证器"):
            self.verifier_calls += 1
        return await self._delegate.chat_json(message)


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--user-id", required=True, type=int)
    parser.add_argument("--document-id", required=True)
    parser.add_argument("--question", default="请分析这份合同的主要风险")
    args = parser.parse_args()

    settings = get_settings()
    if not settings.agent_core_v2_enabled:
        raise SystemExit("AGENT_CORE_V2_ENABLED must be true for this explicit E2E")

    store = ChromaVectorStore(settings.vector_db_path, get_embedding_model())
    retriever = DocumentRetriever(store)
    counting_llm = CountingLLMService(LLMService(settings))
    runner = AgentCoreRunner.from_services(
        retriever=retriever,
        llm_service=counting_llm,  # type: ignore[arg-type]
    )

    started_at = perf_counter()
    verified = await runner.run(
        user_id=args.user_id,
        document_id=args.document_id,
        question=args.question,
    )
    report = AgentReportAdapter().from_verified(
        verified,
        expected_document_id=args.document_id,
    )
    duration_seconds = perf_counter() - started_at

    if any(
        evidence.document_id != args.document_id
        for issue in report.issues
        for evidence in issue.evidence
    ):
        raise RuntimeError("E2E report contains evidence outside document scope")

    first_verified_issue = verified.issues[0] if verified.issues else None
    first_report_issue = report.issues[0] if report.issues else None
    first_evidence = first_report_issue.evidence[0] if first_report_issue else None
    output = {
        "agent_core_v2_enabled": settings.agent_core_v2_enabled,
        "user_id": args.user_id,
        "document_id": args.document_id,
        "duration_seconds": round(duration_seconds, 3),
        "verified_risk_count": len(verified.issues),
        "report_risk_count": len(report.issues),
        "source_count": len(report.sources),
        "risk_level": report.risk_level,
        "llm_calls": {
            "planner": counting_llm.planner_calls,
            "reasoner": counting_llm.reasoner_calls,
            "verifier": counting_llm.verifier_calls,
        },
        "first_verified_citation": (
            {
                "candidate_id": first_verified_issue.candidate_id,
                "evidence_id": first_verified_issue.evidence_ids[0],
                "risk": first_report_issue.risk,
                "filename": first_evidence.filename,
                "page": first_evidence.page,
                "chunk_index": first_evidence.chunk_index,
                "quote": first_evidence.quote,
            }
            if first_verified_issue and first_report_issue and first_evidence
            else None
        ),
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
