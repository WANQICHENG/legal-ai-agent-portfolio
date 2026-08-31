"""P2.6 unified, deterministic legal-agent quality benchmark."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
import json
from pathlib import Path
from statistics import mean
from typing import Any, Mapping, Sequence

from .legal_citation_eval import score_legal_citations
from .legal_reasoning_eval import (
    authority_set_similarity,
    score_legal_reasoning,
)
from .legal_retrieval_benchmark import score_legal_retrieval


class LegalAgentBenchmarkError(ValueError):
    """Raised when P2.6 Gold data or offline observations are invalid."""


@dataclass(frozen=True, slots=True)
class LegalAgentCaseResult:
    case_id: str
    status: str
    retrieval: dict[str, float]
    citation: dict[str, float]
    reasoning: dict[str, float]
    consistency: dict[str, float]


@dataclass(frozen=True, slots=True)
class LegalAgentBenchmarkReport:
    dataset_version: str
    knowledge_version: str
    generated_at: str
    cases: int
    metrics: dict[str, dict[str, float]]
    results: tuple[LegalAgentCaseResult, ...]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def run_legal_agent_benchmark(
    dataset_path: Path,
    observations_path: Path,
    knowledge_directory: Path,
    output_path: Path,
) -> LegalAgentBenchmarkReport:
    dataset_version, cases = _load_cases(dataset_path)
    observations = _load_observations(observations_path)
    knowledge, knowledge_version = _load_knowledge(knowledge_directory)
    results = tuple(
        _evaluate_case(case, observations.get(case["id"]), knowledge)
        for case in cases
    )
    metric_groups = ("retrieval", "citation", "reasoning", "consistency")
    report = LegalAgentBenchmarkReport(
        dataset_version=dataset_version,
        knowledge_version=knowledge_version,
        generated_at=datetime.now(UTC).isoformat(),
        cases=len(results),
        metrics={
            group: _aggregate_group(results, group)
            for group in metric_groups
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
    case: Mapping[str, Any],
    runs_value: Any,
    knowledge: Mapping[str, Mapping[str, Any]],
) -> LegalAgentCaseResult:
    if not isinstance(runs_value, list) or len(runs_value) != 3:
        raise LegalAgentBenchmarkError(
            f"case {case['id']} requires exactly three observations"
        )
    retrieval_runs: list[dict[str, float]] = []
    citation_runs: list[dict[str, float]] = []
    reasoning_runs: list[dict[str, float]] = []
    citation_sets: list[list[Mapping[str, Any]]] = []
    for run in runs_value:
        if not isinstance(run, Mapping):
            raise LegalAgentBenchmarkError("legal-agent observations must be objects")
        retrieved = _objects(run.get("retrieved_articles"))
        issues = _objects(run.get("issues"))
        citations = [
            citation
            for issue in issues
            for citation in _objects(issue.get("legal_citations"))
        ]
        retrieval_runs.append(
            score_legal_retrieval(
                case["expected_authorities"],
                retrieved,
                top_k=int(case.get("top_k", 5)),
            ).to_dict()
        )
        citation_runs.append(
            score_legal_citations(citations, knowledge).to_dict()
        )
        reasoning = score_legal_reasoning(
            issues,
            case["expected_answer_requirements"],
            case["forbidden_claims"],
            knowledge,
        ).to_dict()
        reasoning["severity_accuracy"] = _severity_accuracy(
            issues, case["severity_expectation"]
        )
        reasoning_runs.append(reasoning)
        citation_sets.append(citations)
    return LegalAgentCaseResult(
        case_id=str(case["id"]),
        status="success",
        retrieval=_average_dicts(retrieval_runs),
        citation=_average_dicts(citation_runs),
        reasoning=_average_dicts(reasoning_runs),
        consistency={
            "authority_set_similarity": authority_set_similarity(citation_sets)
        },
    )


def _load_cases(path: Path) -> tuple[str, tuple[Mapping[str, Any], ...]]:
    payload = _json_object(path, "legal-agent Gold dataset")
    if payload.get("sample_only") is not True:
        raise LegalAgentBenchmarkError("legal-agent dataset must be sample_only")
    version = _required_text(payload, "version")
    raw_cases = payload.get("cases")
    if not isinstance(raw_cases, list) or not raw_cases:
        raise LegalAgentBenchmarkError("legal-agent cases must be non-empty")
    cases = tuple(_validate_case(value) for value in raw_cases)
    ids = [str(case["id"]) for case in cases]
    if len(ids) != len(set(ids)):
        raise LegalAgentBenchmarkError("legal-agent case ids must be unique")
    return version, cases


def _validate_case(value: Any) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise LegalAgentBenchmarkError("legal-agent cases must be objects")
    for field in ("id", "contract_type", "question", "risk_category", "severity_expectation"):
        _required_text(value, field)
    authorities = value.get("expected_authorities")
    if not isinstance(authorities, list) or not authorities:
        raise LegalAgentBenchmarkError("expected_authorities must be non-empty")
    for authority in authorities:
        if not isinstance(authority, Mapping):
            raise LegalAgentBenchmarkError("expected authority must be an object")
        _required_text(authority, "law_name")
        numbers = authority.get("article_numbers")
        if not isinstance(numbers, list) or not numbers:
            raise LegalAgentBenchmarkError("article_numbers must be non-empty")
        if any(not isinstance(item, str) or not item.strip() for item in numbers):
            raise LegalAgentBenchmarkError("article_numbers contains an invalid value")
    for field in ("expected_evidence", "expected_answer_requirements", "forbidden_claims"):
        if not isinstance(value.get(field), list):
            raise LegalAgentBenchmarkError(f"{field} must be a list")
    return value


def _load_observations(path: Path) -> Mapping[str, Any]:
    payload = _json_object(path, "legal-agent observations")
    if payload.get("sample_only") is not True:
        raise LegalAgentBenchmarkError("legal-agent observations must be sample_only")
    runs = payload.get("runs")
    if not isinstance(runs, Mapping):
        raise LegalAgentBenchmarkError("legal-agent runs must be an object")
    return runs


def _load_knowledge(
    directory: Path,
) -> tuple[dict[str, Mapping[str, Any]], str]:
    articles: dict[str, Mapping[str, Any]] = {}
    versions: set[str] = set()
    for path in sorted(directory.glob("*.json")):
        payload = _json_object(path, "verified legal knowledge")
        raw_articles = payload.get("articles")
        if not isinstance(raw_articles, list):
            raise LegalAgentBenchmarkError("verified knowledge articles must be a list")
        for article in raw_articles:
            if not isinstance(article, Mapping):
                raise LegalAgentBenchmarkError("verified article must be an object")
            article_id = _required_text(article, "id")
            if article_id in articles:
                raise LegalAgentBenchmarkError("duplicate verified article id")
            articles[article_id] = article
            versions.add(_required_text(article, "version"))
    if not articles:
        raise LegalAgentBenchmarkError("verified legal knowledge is empty")
    return articles, ",".join(sorted(versions))


def _json_object(path: Path, label: str) -> Mapping[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise LegalAgentBenchmarkError(f"cannot load {label}") from exc
    if not isinstance(payload, Mapping):
        raise LegalAgentBenchmarkError(f"{label} must be an object")
    return payload


def _objects(value: Any) -> list[Mapping[str, Any]]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, Mapping)]


def _required_text(value: Mapping[str, Any], field: str) -> str:
    candidate = value.get(field)
    if not isinstance(candidate, str) or not candidate.strip():
        raise LegalAgentBenchmarkError(f"{field} must be non-blank")
    return candidate.strip()


def _severity_accuracy(
    issues: Sequence[Mapping[str, Any]], expected: Any
) -> float:
    if not issues or not isinstance(expected, str):
        return 0.0
    return float(
        any(
            isinstance(issue.get("severity"), str)
            and issue["severity"].casefold() == expected.casefold()
            for issue in issues
        )
    )


def _average_dicts(values: Sequence[Mapping[str, float]]) -> dict[str, float]:
    if not values:
        return {}
    return {
        key: mean(value[key] for value in values)
        for key in values[0]
    }


def _aggregate_group(
    results: Sequence[LegalAgentCaseResult], group: str
) -> dict[str, float]:
    values = [getattr(result, group) for result in results]
    return _average_dicts(values)
