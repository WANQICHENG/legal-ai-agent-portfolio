"""Citation v1 tests for system-owned contract evidence binding."""

import json
import unittest

from app.schemas.evidence import ContractEvidence
from app.skill.executors.contract_review_executor import (
    bind_model_report,
    number_evidence,
    parse_model_legal_risk_report,
    resolve_evidence_ids,
)


def evidence(
    number: int,
    *,
    page: int | None = None,
    filename: str = "contract.pdf",
) -> ContractEvidence:
    return ContractEvidence(
        document_id="doc-1",
        filename=filename,
        page=page,
        chunk_index=number - 1,
        quote=f"真实证据原文 {number}",
    )


def model_report_json(
    evidence_ids: list[str],
    **forged_fields: object,
) -> str:
    issue = {
        "clause": "违约责任",
        "risk": "责任范围可能过宽。",
        "severity": "high",
        "evidence_ids": evidence_ids,
        "suggestion": "建议限定责任范围。",
        **forged_fields,
    }
    return json.dumps(
        {
            "summary": "合同存在违约责任风险。",
            "risk_level": "high",
            "issues": [issue],
            "recommendations": ["建议由律师复核。"],
        },
        ensure_ascii=False,
    )


class EvidenceBindingTest(unittest.TestCase):
    def test_evidence_numbering_follows_retrieval_order(self) -> None:
        retrieved = [evidence(1), evidence(2), evidence(3)]

        evidence_map = number_evidence(retrieved)

        self.assertEqual(list(evidence_map), ["E1", "E2", "E3"])
        self.assertIs(evidence_map["E1"], retrieved[0])
        self.assertIs(evidence_map["E2"], retrieved[1])
        self.assertIs(evidence_map["E3"], retrieved[2])

    def test_e2_binds_all_real_metadata_and_verbatim_quote(self) -> None:
        second = ContractEvidence(
            document_id="real-doc",
            filename="real-contract.pdf",
            page=7,
            chunk_index=11,
            quote="乙方应赔偿甲方因此遭受的全部损失。",
        )
        evidence_map = number_evidence([evidence(1), second])

        report = bind_model_report(
            parse_model_legal_risk_report(model_report_json(["E2"])),
            evidence_map,
        )

        bound = report.issues[0].evidence[0]
        self.assertEqual(bound.document_id, "real-doc")
        self.assertEqual(bound.filename, "real-contract.pdf")
        self.assertEqual(bound.page, 7)
        self.assertEqual(bound.chunk_index, 11)
        self.assertEqual(bound.quote, second.quote)

    def test_model_forged_citation_fields_cannot_override_evidence(self) -> None:
        real = evidence(1, page=3)
        model_report = parse_model_legal_risk_report(
            model_report_json(
                ["E1"],
                page=999,
                filename="forged.pdf",
                chunk_index=999,
                quote="伪造原文",
                document_id="forged-doc",
            )
        )

        report = bind_model_report(model_report, {"E1": real})

        bound = report.issues[0].evidence[0]
        self.assertEqual(bound, real)
        self.assertEqual(bound.page, 3)
        self.assertEqual(bound.quote, "真实证据原文 1")

    def test_unknown_id_is_ignored_and_issue_without_evidence_is_filtered(self) -> None:
        report = bind_model_report(
            parse_model_legal_risk_report(model_report_json(["E999"])),
            {"E1": evidence(1)},
        )

        self.assertEqual(report.risk_level, "unknown")
        self.assertEqual(report.issues, [])
        self.assertEqual(report.sources, [])
        self.assertIn("证据不足", report.summary)

    def test_duplicate_ids_are_removed_and_multiple_ids_keep_order(self) -> None:
        evidence_map = number_evidence([evidence(1), evidence(2), evidence(3)])

        resolved = resolve_evidence_ids(
            ["E1", "E1", "E3", "E999", "E3"],
            evidence_map,
        )

        self.assertEqual(resolved, [evidence_map["E1"], evidence_map["E3"]])

    def test_txt_and_legacy_none_page_bind_normally(self) -> None:
        txt = evidence(1, page=None, filename="contract.txt")
        legacy = evidence(2, page=None, filename="legacy.txt")
        evidence_map = number_evidence([txt, legacy])

        report = bind_model_report(
            parse_model_legal_risk_report(model_report_json(["E1", "E2"])),
            evidence_map,
        )

        self.assertEqual([item.page for item in report.issues[0].evidence], [None, None])
        self.assertEqual(
            [item.quote for item in report.issues[0].evidence],
            [txt.quote, legacy.quote],
        )
        self.assertEqual(len(report.sources), 2)


if __name__ == "__main__":
    unittest.main()
