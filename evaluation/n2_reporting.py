"""Phase N2.2 report models and JSON output."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Mapping, Sequence
from uuid import uuid4

from .n2_models import AuthorizedContractBinding
from .scoring import CaseScores


@dataclass(frozen=True)
class RealCaseResult:
    case_id: str
    question: str
    risk_score: int
    citation_score: int
    structure_score: int
    evidence_page_match_score: int
    evidence_keyword_match_score: int
    total_score: int
    status: str
    runtime_metrics: dict[str, int | float | str | None] | None = None


@dataclass(frozen=True)
class RealEvaluationReport:
    run_id: str
    timestamp: str
    contract: dict[str, str]
    summary: dict[str, int]
    cases: tuple[RealCaseResult, ...]

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def build_real_report(
    contract: AuthorizedContractBinding,
    scored_cases: Sequence[tuple[str, str, CaseScores, int, int]],
    runtime_metrics_by_case: Mapping[
        str,
        Mapping[str, int | float | str | None],
    ]
    | None = None,
) -> RealEvaluationReport:
    results = []
    for case_id, question, scores, page_score, keyword_score in scored_cases:
        total_score = (
            scores.risk_score
            + scores.citation_score
            + scores.structure_score
            + page_score
            + keyword_score
        )
        results.append(
            RealCaseResult(
                case_id=case_id,
                question=question,
                risk_score=scores.risk_score,
                citation_score=scores.citation_score,
                structure_score=scores.structure_score,
                evidence_page_match_score=page_score,
                evidence_keyword_match_score=keyword_score,
                total_score=total_score,
                status="passed" if total_score == 5 else "failed",
                runtime_metrics=(
                    dict(runtime_metrics_by_case[case_id])
                    if runtime_metrics_by_case
                    and case_id in runtime_metrics_by_case
                    else None
                ),
            )
        )
    passed = sum(result.status == "passed" for result in results)
    return RealEvaluationReport(
        run_id=str(uuid4()),
        timestamp=datetime.now(timezone.utc).isoformat(),
        contract={
            "filename": contract.filename,
            "document_id": contract.database_document_id,
        },
        summary={
            "total_cases": len(results),
            "passed": passed,
            "failed": len(results) - passed,
        },
        cases=tuple(results),
    )


def write_real_report(report: RealEvaluationReport, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(report.to_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
