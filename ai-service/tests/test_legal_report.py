import json
import unittest
from unittest.mock import AsyncMock, Mock

from pydantic import ValidationError

from app.rag.retriever import DocumentRetriever
from app.schemas.evidence import ContractEvidence
from app.schemas.legal_report import LegalRiskReport
from app.schemas.model_legal_report import ModelLegalRiskReport
from app.services.llm_service import LLMService
from app.skill.bootstrap import ensure_contract_review_skill
from app.skill.executor import SkillExecutor
from app.skill.executors.contract_review_executor import (
    ContractReviewOutputError,
    parse_model_legal_risk_report,
)


def valid_report_payload() -> dict[str, object]:
    return {
        "summary": "合同存在一项高风险条款。",
        "risk_level": "high",
        "issues": [
            {
                "clause": "自动续期",
                "risk": "终止通知期过长。",
                "severity": "high",
                "evidence_ids": ["E1"],
                "suggestion": "将通知期限缩短至三十日。",
            }
        ],
        "recommendations": ["优先协商自动续期条款。"],
        "sources": [{"forged": "model output must be ignored"}],
    }


def valid_report_json() -> str:
    return json.dumps(valid_report_payload(), ensure_ascii=False)


class ModelLegalRiskReportParsingTest(unittest.TestCase):
    def test_json_is_parsed_into_typed_intermediate_model(self) -> None:
        report = parse_model_legal_risk_report(valid_report_json())

        self.assertIsInstance(report, ModelLegalRiskReport)
        self.assertEqual(report.risk_level, "high")
        self.assertEqual(report.issues[0].severity, "high")
        self.assertEqual(report.issues[0].evidence_ids, ["E1"])
        self.assertFalse(hasattr(report, "sources"))

    def test_json_code_fence_is_tolerated(self) -> None:
        report = parse_model_legal_risk_report(
            f"```json\n{valid_report_json()}\n```"
        )
        self.assertEqual(report.summary, "合同存在一项高风险条款。")

    def test_known_invalid_model_output_shapes_are_rejected(self) -> None:
        invalid_payloads: dict[str, str] = {
            "not_json": "这不是 JSON",
            "truncated_json": '{"summary":"合同风险","risk_level":"high"',
            "invalid_risk_level": json.dumps(
                {**valid_report_payload(), "risk_level": "高风险"},
                ensure_ascii=False,
            ),
            "invalid_severity": json.dumps(
                {
                    **valid_report_payload(),
                    "issues": [
                        {
                            **valid_report_payload()["issues"][0],
                            "severity": "HIGH",
                        }
                    ],
                },
                ensure_ascii=False,
            ),
            "evidence_ids_not_string_list": json.dumps(
                {
                    **valid_report_payload(),
                    "issues": [
                        {
                            **valid_report_payload()["issues"][0],
                            "evidence_ids": "E1",
                        }
                    ],
                },
                ensure_ascii=False,
            ),
            "missing_issues": json.dumps(
                {
                    key: value
                    for key, value in valid_report_payload().items()
                    if key != "issues"
                },
                ensure_ascii=False,
            ),
            "recommendations_not_list": json.dumps(
                {**valid_report_payload(), "recommendations": "请复核"},
                ensure_ascii=False,
            ),
        }

        for case, payload in invalid_payloads.items():
            with self.subTest(case=case):
                with self.assertRaises(ContractReviewOutputError):
                    parse_model_legal_risk_report(payload)

    def test_validation_log_contains_fields_but_not_raw_response(self) -> None:
        payload = json.dumps(
            {**valid_report_payload(), "risk_level": "SECRET-高风险"},
            ensure_ascii=False,
        )

        with self.assertLogs(
            "app.skill.executors.contract_review_executor", level="WARNING"
        ) as logs:
            with self.assertRaises(ContractReviewOutputError):
                parse_model_legal_risk_report(payload)

        diagnostic = "\n".join(logs.output)
        self.assertIn("risk_level", diagnostic)
        self.assertIn("literal_error", diagnostic)
        self.assertIn("response_length=", diagnostic)
        self.assertNotIn("SECRET-高风险", diagnostic)

    def test_final_report_still_rejects_invalid_risk_level(self) -> None:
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
        retriever.search_evidence.return_value = [
            ContractEvidence(
                document_id="doc-1",
                filename="contract.pdf",
                page=2,
                chunk_index=2,
                quote="合同自动续期，须提前九十日通知终止。",
            )
        ]
        llm_service = AsyncMock(spec=LLMService)
        llm_service.chat_json.return_value = valid_report_json()

        result = await SkillExecutor(retriever, llm_service).execute(
            ensure_contract_review_skill(),
            "请审查合同风险",
            {"user_id": "user-a", "top_k": 3, "document_id": "doc-1"},
        )

        retriever.search_evidence.assert_called_once_with(
            "请审查合同风险", "user-a", 3, "doc-1"
        )
        llm_service.chat_json.assert_awaited_once()
        llm_service.chat.assert_not_awaited()
        prompt = llm_service.chat_json.await_args.args[0]
        self.assertIn("只能根据上方提供的编号证据分析", prompt)
        self.assertIn('"evidence_ids": ["E2"]', prompt)
        self.assertIn("low, medium, high, critical, unknown", prompt)
        self.assertIn("禁止使用“高风险”“中风险”“严重”", prompt)
        self.assertIsInstance(result.analysis, LegalRiskReport)
        self.assertEqual(result.analysis.issues[0].evidence[0].page, 2)
        self.assertEqual(
            result.analysis.sources,
            [
                {
                    "document_id": "doc-1",
                    "filename": "contract.pdf",
                    "page": 2,
                    "chunk_index": 2,
                }
            ],
        )

    async def test_empty_retrieval_returns_unknown_report_without_llm_call(self) -> None:
        retriever = Mock(spec=DocumentRetriever)
        retriever.search_evidence.return_value = []
        llm_service = AsyncMock(spec=LLMService)

        result = await SkillExecutor(retriever, llm_service).execute(
            ensure_contract_review_skill(),
            "请审查合同风险",
            {"user_id": "user-a", "top_k": 5, "document_id": "missing-doc"},
        )

        retriever.search_evidence.assert_called_once_with(
            "请审查合同风险", "user-a", 5, "missing-doc"
        )
        self.assertEqual(result.analysis.risk_level, "unknown")
        self.assertEqual(result.analysis.issues, [])
        self.assertEqual(result.analysis.sources, [])
        self.assertIn("证据不足", result.analysis.summary)
        llm_service.chat.assert_not_awaited()
        llm_service.chat_json.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
