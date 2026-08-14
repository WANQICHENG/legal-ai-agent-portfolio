import json
import unittest
from unittest.mock import AsyncMock, Mock

from langchain_core.documents import Document
from pydantic import ValidationError

from app.rag.retriever import DocumentRetriever
from app.schemas.legal_report import LegalRiskReport
from app.services.llm_service import LLMService
from app.skill.bootstrap import ensure_contract_review_skill
from app.skill.executor import SkillExecutor
from app.skill.executors.contract_review_executor import (
    ContractReviewOutputError,
    parse_legal_risk_report,
)


def valid_report_json() -> str:
    return json.dumps(
        {
            "summary": "合同存在一项高风险条款。",
            "risk_level": "high",
            "issues": [
                {
                    "clause": "自动续期",
                    "risk": "终止通知期过长。",
                    "severity": "high",
                    "evidence": "[资料1] 约定提前九十日通知。",
                    "suggestion": "将通知期限缩短至三十日。",
                }
            ],
            "recommendations": ["优先协商自动续期条款。"],
            "sources": [{"forged": "model output must be ignored"}],
        },
        ensure_ascii=False,
    )


class LegalRiskReportParsingTest(unittest.TestCase):
    def test_json_is_parsed_and_fields_are_validated(self) -> None:
        report = parse_legal_risk_report(valid_report_json())

        self.assertIsInstance(report, LegalRiskReport)
        self.assertEqual(report.risk_level, "high")
        self.assertEqual(report.issues[0].severity, "high")
        self.assertEqual(report.issues[0].clause, "自动续期")

    def test_json_code_fence_is_tolerated(self) -> None:
        report = parse_legal_risk_report(f"```json\n{valid_report_json()}\n```")
        self.assertEqual(report.summary, "合同存在一项高风险条款。")

    def test_invalid_json_or_fields_are_rejected(self) -> None:
        with self.assertRaises(ContractReviewOutputError):
            parse_legal_risk_report('{"summary": "missing fields"}')

        with self.assertRaises(ValidationError):
            LegalRiskReport.model_validate(
                {
                    "summary": "report",
                    "risk_level": "extreme",
                    "issues": [],
                    "recommendations": [],
                    "sources": [],
                }
            )


class StructuredContractReviewExecutorTest(unittest.IsolatedAsyncioTestCase):
    async def test_mocked_rag_and_deepseek_return_validated_report(self) -> None:
        retriever = Mock(spec=DocumentRetriever)
        retriever.search.return_value = [
            Document(
                page_content="合同自动续期，须提前九十日通知终止。",
                metadata={"document_id": "doc-1", "chunk_index": 2},
            )
        ]
        llm_service = AsyncMock(spec=LLMService)
        llm_service.chat.return_value = valid_report_json()

        result = await SkillExecutor(retriever, llm_service).execute(
            ensure_contract_review_skill(),
            "请审查合同风险",
            {"user_id": "user-a", "top_k": 3},
        )

        retriever.search.assert_called_once_with("请审查合同风险", "user-a", 3)
        llm_service.chat.assert_awaited_once()
        self.assertIn("只返回一个合法 JSON 对象", llm_service.chat.await_args.args[0])
        self.assertIsInstance(result.analysis, LegalRiskReport)
        self.assertEqual(
            result.analysis.sources,
            [{"document_id": "doc-1", "chunk_index": 2}],
        )

    async def test_empty_retrieval_returns_unknown_report_without_llm_call(self) -> None:
        retriever = Mock(spec=DocumentRetriever)
        retriever.search.return_value = []
        llm_service = AsyncMock(spec=LLMService)

        result = await SkillExecutor(retriever, llm_service).execute(
            ensure_contract_review_skill(),
            "请审查合同风险",
            {"user_id": "user-a", "top_k": 5},
        )

        self.assertEqual(result.analysis.risk_level, "unknown")
        self.assertEqual(result.analysis.issues, [])
        self.assertEqual(result.analysis.sources, [])
        self.assertIn("证据不足", result.analysis.summary)
        llm_service.chat.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()

