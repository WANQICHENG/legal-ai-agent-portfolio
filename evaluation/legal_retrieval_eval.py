"""Deterministic P2.5 evaluation for the isolated Legal Retriever."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from statistics import mean
from typing import Any, Mapping, Protocol, Sequence

from legal_knowledge.retrieval_models import (
    LegalRetrievalQuery,
    LegalRetrievalResult,
)


class LegalRetrievalEvaluationError(ValueError):
    """Raised when retrieval Gold data or observations are invalid."""


@dataclass(frozen=True, slots=True)
class LegalRetrievalGoldCase:
    case_id: str
    question: str
    expected_article_ids: tuple[str, ...]
    expected_laws: tuple[str, ...]
    expected_category: str
    expected_version: str
    top_k: int


@dataclass(frozen=True, slots=True)
class LegalRetrievalCaseResult:
    case_id: str
    article_recall_at_k: float
    law_accuracy: float
    version_accuracy: float
    wrong_law_rate: float
    citation_source_accuracy: float
    returned_article_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class LegalRetrievalEvaluationReport:
    version: str
    cases: int
    metrics: dict[str, float]
    results: tuple[LegalRetrievalCaseResult, ...]

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


class LegalRetrievalAdapter(Protocol):
    def search_legal(
        self,
        request: LegalRetrievalQuery,
    ) -> list[LegalRetrievalResult]: ...


def load_legal_retrieval_cases(
    path: Path,
) -> tuple[str, tuple[LegalRetrievalGoldCase, ...]]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise LegalRetrievalEvaluationError(
            "cannot load legal retrieval dataset"
        ) from exc
    if not isinstance(payload, Mapping) or payload.get("sample_only") is not True:
        raise LegalRetrievalEvaluationError(
            "legal retrieval dataset must be sample_only"
        )
    version = _text(payload, "version")
    raw_cases = payload.get("cases")
    if not isinstance(raw_cases, list) or len(raw_cases) != 10:
        raise LegalRetrievalEvaluationError(
            "legal retrieval dataset requires exactly 10 cases"
        )
    cases = tuple(_case(item) for item in raw_cases)
    case_ids = [case.case_id for case in cases]
    if len(case_ids) != len(set(case_ids)):
        raise LegalRetrievalEvaluationError("retrieval case_id values must be unique")
    return version, cases


def run_legal_retrieval_evaluation(
    retriever: LegalRetrievalAdapter,
    dataset_path: Path,
    output_path: Path,
) -> LegalRetrievalEvaluationReport:
    version, cases = load_legal_retrieval_cases(dataset_path)
    results = tuple(_evaluate_case(retriever, case) for case in cases)
    metric_names = (
        "article_recall_at_k",
        "law_accuracy",
        "version_accuracy",
        "wrong_law_rate",
        "citation_source_accuracy",
    )
    report = LegalRetrievalEvaluationReport(
        version=version,
        cases=len(results),
        metrics={
            name: mean(getattr(result, name) for result in results)
            for name in metric_names
        },
        results=results,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(report.to_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return report


def _evaluate_case(
    retriever: LegalRetrievalAdapter,
    case: LegalRetrievalGoldCase,
) -> LegalRetrievalCaseResult:
    results = retriever.search_legal(
        LegalRetrievalQuery(
            query_text=case.question,
            risk_category=case.expected_category,
            top_k=case.top_k,
        )
    )
    expected_ids = set(case.expected_article_ids)
    hits = [result for result in results if result.article_id in expected_ids]
    laws = [str(result.metadata.get("law_name") or "") for result in results]
    return LegalRetrievalCaseResult(
        case_id=case.case_id,
        article_recall_at_k=_ratio(len({item.article_id for item in hits}), len(expected_ids)),
        law_accuracy=float(any(law in case.expected_laws for law in laws)),
        version_accuracy=_ratio(
            sum(item.provenance.version == case.expected_version for item in hits),
            len(expected_ids),
        ),
        wrong_law_rate=_ratio(
            sum(law not in case.expected_laws for law in laws),
            len(laws),
        ),
        citation_source_accuracy=_ratio(
            sum(_valid_source(item) for item in hits),
            len(expected_ids),
        ),
        returned_article_ids=tuple(item.article_id for item in results),
    )


def _valid_source(result: LegalRetrievalResult) -> bool:
    provenance = result.provenance
    return bool(
        provenance.article_id == result.article_id
        and provenance.document_id == result.document_id
        and provenance.version == result.metadata.get("version")
        and provenance.content_hash == result.metadata.get("content_hash")
        and provenance.source_url == result.metadata.get("source_url")
    )


def _case(value: Any) -> LegalRetrievalGoldCase:
    if not isinstance(value, Mapping):
        raise LegalRetrievalEvaluationError("retrieval cases must be objects")
    top_k = value.get("top_k")
    if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k <= 0:
        raise LegalRetrievalEvaluationError("retrieval top_k must be positive")
    return LegalRetrievalGoldCase(
        case_id=_text(value, "case_id"),
        question=_text(value, "question"),
        expected_article_ids=_strings(value, "expected_article_ids"),
        expected_laws=_strings(value, "expected_laws"),
        expected_category=_text(value, "expected_category"),
        expected_version=_text(value, "expected_version"),
        top_k=top_k,
    )


def _text(value: Mapping[str, Any], field: str) -> str:
    candidate = value.get(field)
    if not isinstance(candidate, str) or not candidate.strip():
        raise LegalRetrievalEvaluationError(f"{field} must be non-blank")
    return candidate.strip()


def _strings(value: Mapping[str, Any], field: str) -> tuple[str, ...]:
    candidate = value.get(field)
    if not isinstance(candidate, list) or not candidate:
        raise LegalRetrievalEvaluationError(f"{field} must be a non-empty list")
    if any(not isinstance(item, str) or not item.strip() for item in candidate):
        raise LegalRetrievalEvaluationError(f"{field} contains an invalid value")
    return tuple(item.strip() for item in candidate)


def _ratio(numerator: int, denominator: int) -> float:
    return numerator / denominator if denominator else 0.0
