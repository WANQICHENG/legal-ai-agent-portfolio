from __future__ import annotations

import json
import unittest

from pydantic import ValidationError

from app.agent_core.citation_builder import (
    build_legal_citation,
    build_legal_citation_sources,
)
from app.agent_core.citation_validator import (
    LegalCitationValidationError,
    validate_legal_citation,
)
from app.agent_core.errors import AgentReportAdapterError
from app.agent_core.nodes.verifier import SemanticVerifier
from app.agent_core.profiles import COMMERCIAL_LEGAL_REVIEW_PROFILE
from app.agent_core.report_adapter import AgentReportAdapter
from app.agent_core.schemas import (
    AgentRuntimeContext,
    CandidateRiskIssue,
    EvidenceEntry,
    LegalCitation,
    LegalEvidence,
    LegalEvidenceEntry,
    RiskEvidenceBinding,
    VerifiedAgentResult,
    VerifiedRiskIssue,
)
from app.agent_core.state import create_agent_state
from app.schemas.evidence import ContractEvidence


def contract_evidence() -> ContractEvidence:
    return ContractEvidence(
        document_id="doc-A",
        filename="contract.pdf",
        page=2,
        chunk_index=1,
        quote="甲方应当在收到发票后九十日内付款。",
    )


def legal_entry() -> LegalEvidenceEntry:
    return LegalEvidenceEntry(
        evidence_id="L1",
        evidence=LegalEvidence(
            article_id="civil-code-509",
            law_name="中华人民共和国民法典",
            article_number="第五百零九条",
            content="当事人应当按照约定全面履行自己的义务。",
            category="contract",
            status="active",
            effective_date="2021-01-01",
            source="sample-source",
            score=0.95,
        ),
    )


def contract_entry() -> EvidenceEntry:
    return EvidenceEntry(evidence_id="E1", evidence=contract_evidence())


class RecordingLLM:
    def __init__(self, response: dict[str, object]) -> None:
        self.response = response
        self.messages: list[str] = []

    async def chat_json(
        self, message: str, *, max_tokens: int = 4096, timeout_seconds: float = 60.0
    ) -> str:
        self.messages.append(message)
        return json.dumps(self.response, ensure_ascii=False)


def legal_candidate(*, legal_ids: list[str]) -> CandidateRiskIssue:
    return CandidateRiskIssue(
        candidate_id="R1",
        clause="付款条款",
        risk="依据民法典，该条款的合法性和履行责任需要审查。",
        severity="medium",
        evidence_ids=["E1"],
        legal_evidence_ids=legal_ids,
        requires_legal_evidence=True,
        suggestion="建议依法明确付款义务。",
    )


def verifier_state(*, include_legal: bool, legal_ids: list[str]):
    state = create_agent_state(
        runtime=AgentRuntimeContext(
            run_id="citation-run",
            user_id=1,
            document_id="doc-A",
            skill="commercial-legal.review",
        ),
        question="分析付款风险",
        skill_profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
    )
    state["evidence_pool"] = [contract_entry()]
    state["contract_evidence"] = [contract_entry()]
    state["legal_evidence"] = [legal_entry()] if include_legal else []
    state["candidate_issues"] = [legal_candidate(legal_ids=legal_ids)]
    return state


class LegalCitationModelAndBuilderTest(unittest.TestCase):
    def test_legal_citation_model_and_builder_copy_trusted_metadata(self) -> None:
        citation = build_legal_citation(legal_entry())

        self.assertEqual(citation.citation_id, "LC1")
        self.assertEqual(citation.evidence_id, "L1")
        self.assertEqual(citation.article_id, "civil-code-509")
        self.assertEqual(citation.article_number, "第五百零九条")
        self.assertEqual(citation.status, "active")
        self.assertEqual(citation.source, "sample-source")

    def test_invalid_status_and_blank_article_number_are_rejected(self) -> None:
        payload = build_legal_citation(legal_entry()).model_dump()
        for field, value in (
            ("status", "invalid"),
            ("article_number", " "),
        ):
            with self.subTest(field=field):
                invalid = {**payload, field: value}
                with self.assertRaises(ValidationError):
                    LegalCitation.model_validate(invalid)

    def test_wrong_article_number_is_rejected_against_legal_evidence(self) -> None:
        valid = build_legal_citation(legal_entry())
        forged = valid.model_copy(update={"article_number": "第五百一十条"})

        with self.assertRaisesRegex(
            LegalCitationValidationError,
            "article_number",
        ):
            validate_legal_citation(forged, [legal_entry()])

    def test_unknown_article_evidence_is_rejected(self) -> None:
        citation = build_legal_citation(legal_entry())

        with self.assertRaisesRegex(
            LegalCitationValidationError,
            "does not exist",
        ):
            validate_legal_citation(citation, [])

    def test_evidence_binding_keeps_contract_and_legal_ids_separate(self) -> None:
        binding = RiskEvidenceBinding(
            contract_citations=["E1"],
            legal_citations=["L1"],
        )

        self.assertEqual(binding.contract_citations, ["E1"])
        self.assertEqual(binding.legal_citations, ["L1"])
        with self.assertRaises(ValidationError):
            RiskEvidenceBinding(
                contract_citations=["L1"],
                legal_citations=["E1"],
            )

    def test_verified_risk_requires_explicit_contract_binding(self) -> None:
        with self.assertRaisesRegex(
            ValidationError,
            "contract evidence binding",
        ):
            VerifiedRiskIssue(
                candidate_id="R1",
                clause="付款条款",
                risk="付款期限较长。",
                severity="medium",
                evidence_ids=["E1"],
                evidence=[contract_evidence()],
                suggestion="建议缩短付款期限。",
            )

    def test_source_serialization_excludes_legal_content(self) -> None:
        sources = build_legal_citation_sources(
            [build_legal_citation(legal_entry())]
        )

        self.assertEqual(
            sources,
            [
                {
                    "type": "legal",
                    "citation_id": "LC1",
                    "evidence_id": "L1",
                    "article_id": "civil-code-509",
                    "law_name": "中华人民共和国民法典",
                    "article_number": "第五百零九条",
                    "status": "active",
                    "effective_date": "2021-01-01",
                    "source": "sample-source",
                }
            ],
        )
        self.assertNotIn("content", sources[0])


class LegalCitationVerifierTest(unittest.IsolatedAsyncioTestCase):
    async def test_legal_conclusion_without_legal_evidence_is_rejected(self) -> None:
        llm = RecordingLLM({})
        update = await SemanticVerifier(llm).verify(
            verifier_state(include_legal=False, legal_ids=[])
        )

        self.assertEqual(llm.messages, [])
        self.assertEqual(
            update["verification"].issues[0].reason_code,
            "legal_evidence_insufficient",
        )
        self.assertEqual(update["final_result"].issues, [])

    async def test_supported_risk_binds_contract_and_legal_citations(self) -> None:
        llm = RecordingLLM(
            {
                "candidate_id": "R1",
                "status": "supported",
                "supported_evidence_ids": ["E1"],
                "supported_legal_evidence_ids": ["L1"],
                "reason_code": "supported_by_contract_and_law",
                "retry_queries": [],
            }
        )

        update = await SemanticVerifier(llm).verify(
            verifier_state(include_legal=True, legal_ids=["L1"])
        )
        issue = update["final_result"].issues[0]

        self.assertEqual(issue.evidence_binding.contract_citations, ["E1"])
        self.assertEqual(issue.evidence_binding.legal_citations, ["L1"])
        self.assertEqual(issue.legal_citations[0].citation_id, "LC1")
        self.assertEqual(issue.legal_citations[0].evidence_id, "L1")
        self.assertTrue(issue.requires_legal_evidence)

    async def test_contract_only_risk_remains_supported(self) -> None:
        state = verifier_state(include_legal=False, legal_ids=[])
        state["candidate_issues"] = [
            CandidateRiskIssue(
                candidate_id="R1",
                clause="付款条款",
                risk="付款期限较长。",
                severity="medium",
                evidence_ids=["E1"],
                suggestion="建议缩短付款期限。",
            )
        ]
        llm = RecordingLLM(
            {
                "candidate_id": "R1",
                "status": "supported",
                "supported_evidence_ids": ["E1"],
                "reason_code": "contract_evidence_supported",
                "retry_queries": [],
            }
        )

        update = await SemanticVerifier(llm).verify(state)
        issue = update["final_result"].issues[0]

        self.assertEqual(issue.evidence_binding.contract_citations, ["E1"])
        self.assertEqual(issue.evidence_binding.legal_citations, [])
        self.assertEqual(issue.legal_citations, [])
        self.assertFalse(issue.requires_legal_evidence)


class LegalCitationReportAdapterTest(unittest.TestCase):
    def test_report_keeps_contract_source_and_adds_validated_legal_source(
        self,
    ) -> None:
        entry = legal_entry()
        citation = build_legal_citation(entry)
        verified = VerifiedAgentResult(
            summary="识别到一项风险。",
            issues=[
                VerifiedRiskIssue(
                    candidate_id="R1",
                    clause="付款条款",
                    risk="依据民法典应按约履行。",
                    severity="medium",
                    evidence_ids=["E1"],
                    evidence=[contract_evidence()],
                    legal_evidence=[entry.evidence],
                    legal_citations=[citation],
                    evidence_binding=RiskEvidenceBinding(
                        contract_citations=["E1"],
                        legal_citations=["L1"],
                    ),
                    suggestion="建议明确付款义务。",
                    risk_category="PAYMENT_RISK",
                    requires_legal_evidence=True,
                )
            ],
        )

        report = AgentReportAdapter().from_verified(
            verified,
            expected_document_id="doc-A",
        )

        self.assertEqual(report.sources[0]["document_id"], "doc-A")
        self.assertEqual(report.sources[0]["page"], 2)
        self.assertEqual(report.sources[1]["type"], "legal")
        self.assertEqual(report.sources[1]["citation_id"], "LC1")
        self.assertEqual(report.sources[1]["article_number"], "第五百零九条")
        self.assertNotIn("content", report.sources[1])
        self.assertNotIn("evidence_binding", report.issues[0].model_dump())
        self.assertEqual(report.issues[0].risk_category, "PAYMENT_RISK")
        self.assertTrue(report.issues[0].requires_legal_evidence)
        self.assertEqual(report.issues[0].legal_citation_ids, ["LC1"])

    def test_report_rejects_forged_legal_article_number(self) -> None:
        entry = legal_entry()
        forged = build_legal_citation(entry).model_copy(
            update={"article_number": "第五百一十条"}
        )
        verified = VerifiedAgentResult(
            summary="风险。",
            issues=[
                VerifiedRiskIssue(
                    candidate_id="R1",
                    clause="付款条款",
                    risk="依据民法典应按约履行。",
                    severity="medium",
                    evidence_ids=["E1"],
                    evidence=[contract_evidence()],
                    legal_evidence=[entry.evidence],
                    legal_citations=[forged],
                    evidence_binding=RiskEvidenceBinding(
                        contract_citations=["E1"],
                        legal_citations=["L1"],
                    ),
                    suggestion="建议明确付款义务。",
                )
            ],
        )

        with self.assertRaisesRegex(
            AgentReportAdapterError,
            "legal citation validation failed",
        ):
            AgentReportAdapter().from_verified(
                verified,
                expected_document_id="doc-A",
            )


if __name__ == "__main__":
    unittest.main()
