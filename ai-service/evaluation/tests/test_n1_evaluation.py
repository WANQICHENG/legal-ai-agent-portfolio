from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any, Mapping


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from evaluation.models import EvaluationCase, load_case
from evaluation.reporting import build_report, write_report
from evaluation.runner import EvaluationRunner
from evaluation.scoring import CaseScores, score_case


def case_payload() -> dict[str, Any]:
    return {
        "case_id": "payment-risk-001",
        "contract_file": "sample-contract.pdf",
        "question": "请分析合同付款期限风险",
        "expected": {
            "risk_categories": ["payment"],
            "expected_pages": [2],
            "required_keywords": ["付款期限"],
        },
    }


def agent_report(*, evidence: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    return {
        "summary": "付款期限较长，需要关注资金占用风险。",
        "risk_level": "high",
        "issues": [
            {
                "clause": "付款期限",
                "risk": "付款期限可能造成回款延迟",
                "severity": "high",
                "evidence": evidence
                if evidence is not None
                else [
                    {
                        "document_id": "doc-1",
                        "filename": "sample-contract.pdf",
                        "page": 2,
                        "chunk_index": 1,
                        "quote": "甲方应在收到发票后九十日内付款。",
                    }
                ],
                "suggestion": "缩短付款期限。",
            }
        ],
        "recommendations": ["重新协商付款期限。"],
        "sources": [],
    }


def test_case_json_parses_successfully(tmp_path: Path) -> None:
    path = tmp_path / "payment-risk-001.json"
    path.write_text(json.dumps(case_payload(), ensure_ascii=False), encoding="utf-8")

    case = load_case(path)

    assert case.case_id == "payment-risk-001"
    assert case.expected.risk_categories == ("payment",)
    assert case.expected.expected_pages == (2,)


def test_scoring_functions_return_expected_values() -> None:
    case = EvaluationCase.from_dict(case_payload())

    scores = score_case(case, agent_report())

    assert scores == CaseScores(risk_score=1, citation_score=1, structure_score=1)


def test_missing_evidence_fails_citation_score() -> None:
    case = EvaluationCase.from_dict(case_payload())

    scores = score_case(case, agent_report(evidence=[]))

    assert scores.risk_score == 1
    assert scores.citation_score == 0
    assert scores.structure_score == 1


def test_report_generation_is_deterministic(tmp_path: Path) -> None:
    report = build_report(
        [
            ("case-1", CaseScores(1, 1, 1)),
            ("case-2", CaseScores(0, 1, 0)),
        ]
    )
    output = tmp_path / "latest.json"

    write_report(report, output)
    payload = json.loads(output.read_text(encoding="utf-8"))

    assert payload["total_cases"] == 2
    assert payload["summary"] == {
        "risk_detection_accuracy": 0.5,
        "citation_accuracy": 1.0,
        "structure_accuracy": 0.5,
    }


class MockAgentClient:
    def __init__(self, response: Mapping[str, Any]) -> None:
        self.response = response
        self.calls: list[str] = []

    def evaluate(self, case: EvaluationCase) -> Mapping[str, Any]:
        self.calls.append(case.case_id)
        return self.response


def test_runner_uses_mock_agent_response_and_writes_latest_report(tmp_path: Path) -> None:
    case_directory = tmp_path / "cases"
    case_directory.mkdir()
    (case_directory / "payment.json").write_text(
        json.dumps(case_payload(), ensure_ascii=False), encoding="utf-8"
    )
    output = tmp_path / "reports" / "latest.json"
    client = MockAgentClient(
        {"skill": "commercial-legal.review", "analysis": agent_report(), "sources": []}
    )

    report = EvaluationRunner(client).run(case_directory, output)

    assert client.calls == ["payment-risk-001"]
    assert report.total_cases == 1
    assert report.results[0].risk_score == 1
    assert output.exists()
