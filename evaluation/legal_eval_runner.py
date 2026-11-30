"""Deterministic external evaluator for P1 Legal Agent quality baselines."""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from statistics import mean
from typing import Any, Mapping, Protocol, Sequence

from .legal_eval_models import (
    EvaluationResult, ExpectedEvidence, ExpectedRisk, GoldCase, GoldQuestion,
    LegalEvaluationError, LegalEvaluationReport, load_legal_gold_dataset,
)


class LegalAgentExecutionAdapter(Protocol):
    def execute(self, case: GoldCase, question: GoldQuestion, run_number: int) -> Mapping[str, Any]: ...


@dataclass(frozen=True)
class _RunMetrics:
    risk_precision: float
    risk_recall: float
    risk_f1: float
    severity_accuracy: float
    evidence_coverage: float
    citation_accuracy: float
    unsupported_claim_rate: float
    categories: frozenset[str]
    severities: tuple[tuple[str, str], ...]
    citations: frozenset[str]


class BaselineFileAgentAdapter:
    """Replays sample-only Agent-shaped observations; never invokes an Agent."""

    def __init__(self, path: Path) -> None:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise LegalEvaluationError("cannot load legal baseline observations") from exc
        if not isinstance(payload, dict) or payload.get("sample_only") is not True:
            raise LegalEvaluationError("legal baseline observations must be sample_only")
        observations = payload.get("observations")
        if not isinstance(observations, dict):
            raise LegalEvaluationError("baseline observations must be an object")
        self._observations = observations

    def execute(self, case: GoldCase, question: GoldQuestion, run_number: int) -> Mapping[str, Any]:
        del question, run_number
        observation = self._observations.get(case.case_id)
        if not isinstance(observation, dict):
            raise LegalEvaluationError("baseline observation is missing for a case")
        return observation


class LegalEvaluationRunner:
    """Runs each Gold question three times through an injected external adapter."""

    def __init__(self, adapter: LegalAgentExecutionAdapter, *, repeat_count: int = 3) -> None:
        if repeat_count != 3:
            raise LegalEvaluationError("P1 consistency evaluation requires exactly 3 runs")
        self._adapter = adapter
        self._repeat_count = repeat_count

    def run(self, dataset_path: Path, output_path: Path) -> LegalEvaluationReport:
        dataset = load_legal_gold_dataset(dataset_path)
        results = tuple(self._evaluate_case(case) for case in dataset.cases)
        report = LegalEvaluationReport(
            version="v0.4-baseline",
            cases=len(results),
            metrics=_aggregate_metrics(results),
            results=results,
        )
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(report.to_dict(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        return report

    def _evaluate_case(self, case: GoldCase) -> EvaluationResult:
        observations: list[_RunMetrics] = []
        errors: list[str] = []
        for question in case.questions:
            for run_number in range(1, self._repeat_count + 1):
                try:
                    response = self._adapter.execute(case, question, run_number)
                    observations.append(_score_run(question, _extract_report(response)))
                except (LegalEvaluationError, TypeError, ValueError):
                    errors.append("evaluation_observation_invalid")
        metrics = _average_run_metrics(observations)
        metrics.update(_consistency_metrics(observations))
        return EvaluationResult(
            case_id=case.case_id,
            status="success" if observations and not errors else "failed",
            metrics=metrics,
            errors=tuple(errors),
            runtime={
                "runs_requested": len(case.questions) * self._repeat_count,
                "runs_observed": len(observations),
                "average_duration_ms": None,
            },
        )


def _extract_report(response: Mapping[str, Any]) -> Mapping[str, Any]:
    candidate: Any = response
    data = response.get("data")
    if isinstance(data, dict):
        candidate = data
    if not isinstance(candidate, dict):
        raise LegalEvaluationError("Agent response envelope is invalid")
    analysis = candidate.get("analysis")
    if isinstance(analysis, dict):
        candidate = analysis
    if not isinstance(candidate, dict) or not isinstance(candidate.get("issues"), list):
        raise LegalEvaluationError("Agent response does not contain a report")
    return candidate


def _score_run(question: GoldQuestion, report: Mapping[str, Any]) -> _RunMetrics:
    issues = [item for item in report.get("issues", []) if isinstance(item, dict)]
    matches = _match_risks(question.expected_risks, issues)
    matched_indexes = {issue_index for _, issue_index in matches}
    precision = _ratio(len(matched_indexes), len(issues))
    recall = _ratio(len(matches), len(question.expected_risks))
    valid_evidence_indexes = {
        index for index, issue in enumerate(issues) if _valid_contract_evidence(issue)
    }
    citation_scores = [
        _citation_score(expected, issues[index], report)
        for expected, index in matches
    ]
    unsupported = sum(
        1 for issue in issues
        if not _valid_contract_evidence(issue) or not _legal_citations(issue, report)
    )
    severity_accuracy = _ratio(
        sum(
            1
            for expected, index in matches
            if str(issues[index].get("severity", "")).casefold() == expected.severity
        ),
        len(question.expected_risks),
    )
    return _RunMetrics(
        risk_precision=precision,
        risk_recall=recall,
        risk_f1=_f1(precision, recall),
        severity_accuracy=severity_accuracy,
        evidence_coverage=_ratio(len(valid_evidence_indexes), len(issues)),
        citation_accuracy=mean(citation_scores) if citation_scores else 0.0,
        unsupported_claim_rate=_ratio(unsupported, len(issues)),
        categories=frozenset(_issue_category(issue) for issue in issues),
        severities=tuple(sorted(
            (_issue_category(issue), str(issue.get("severity", "")).casefold())
            for issue in issues
        )),
        citations=frozenset(
            key for issue in issues for key in _citation_keys(issue, report)
        ),
    )


def _match_risks(
    expected_risks: Sequence[ExpectedRisk],
    issues: Sequence[Mapping[str, Any]],
) -> list[tuple[ExpectedRisk, int]]:
    matches: list[tuple[ExpectedRisk, int]] = []
    used: set[int] = set()
    for expected in expected_risks:
        for index, issue in enumerate(issues):
            if index in used:
                continue
            category_matches = _issue_category(issue) == expected.category
            keyword_matches = any(
                keyword.casefold() in _issue_text(issue)
                for keyword in expected.keywords
            )
            if category_matches or keyword_matches:
                matches.append((expected, index))
                used.add(index)
                break
    return matches


def _issue_category(issue: Mapping[str, Any]) -> str:
    for field in ("category", "risk_category"):
        value = issue.get(field)
        if isinstance(value, str) and value.strip():
            return value.strip().casefold()
    return "unknown"


def _issue_text(issue: Mapping[str, Any]) -> str:
    return " ".join(
        value.casefold()
        for value in (
            issue.get("category"), issue.get("risk_category"),
            issue.get("clause"), issue.get("risk"),
        )
        if isinstance(value, str)
    )


def _valid_contract_evidence(issue: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    raw = issue.get("evidence")
    if not isinstance(raw, list):
        return []
    valid = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        page, chunk = item.get("page"), item.get("chunk_index")
        quote, document_id = item.get("quote"), item.get("document_id")
        if (
            isinstance(page, int) and not isinstance(page, bool) and page > 0
            and isinstance(chunk, int) and not isinstance(chunk, bool) and chunk >= 0
            and isinstance(quote, str) and bool(quote.strip())
            and isinstance(document_id, str) and bool(document_id.strip())
        ):
            valid.append(item)
    return valid


def _legal_citations(issue: Mapping[str, Any], report: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    candidates: list[Any] = []
    direct = issue.get("legal_citations")
    if isinstance(direct, list):
        candidates.extend(direct)
    sources = report.get("sources")
    if isinstance(sources, list):
        candidates.extend(
            item for item in sources
            if isinstance(item, dict) and item.get("type") == "legal"
        )
    return [
        item for item in candidates
        if isinstance(item, dict)
        and isinstance(item.get("law_name"), str) and bool(item["law_name"].strip())
        and isinstance(item.get("article_number"), str) and bool(item["article_number"].strip())
    ]


def _citation_score(
    expected: ExpectedRisk,
    issue: Mapping[str, Any],
    report: Mapping[str, Any],
) -> float:
    evidence = _valid_contract_evidence(issue)
    matched_evidence = sum(
        1 for expected_item in expected.expected_evidence
        if any(_expected_evidence_matches(item, expected_item) for item in evidence)
    )
    contract_score = matched_evidence / len(expected.expected_evidence)
    law_names = [
        str(item.get("law_name", "")).casefold()
        for item in _legal_citations(issue, report)
    ]
    legal_score = sum(
        1 for reference in expected.legal_reference
        if any(reference.casefold() in law_name for law_name in law_names)
    ) / len(expected.legal_reference)
    return (contract_score + legal_score) / 2


def _expected_evidence_matches(actual: Mapping[str, Any], expected: ExpectedEvidence) -> bool:
    if actual.get("page") != expected.page:
        return False
    return expected.chunk_index is None or actual.get("chunk_index") == expected.chunk_index


def _citation_keys(issue: Mapping[str, Any], report: Mapping[str, Any]) -> set[str]:
    keys = {
        f"contract:{item.get('document_id')}:{item.get('page')}:{item.get('chunk_index')}"
        for item in _valid_contract_evidence(issue)
    }
    keys.update(
        f"legal:{item.get('law_name')}:{item.get('article_number')}"
        for item in _legal_citations(issue, report)
    )
    return keys


def _average_run_metrics(runs: Sequence[_RunMetrics]) -> dict[str, float]:
    names = (
        "risk_precision", "risk_recall", "risk_f1", "severity_accuracy", "evidence_coverage",
        "citation_accuracy", "unsupported_claim_rate",
    )
    if not runs:
        return {name: 0.0 for name in names}
    return {name: mean(getattr(run, name) for run in runs) for name in names}


def _consistency_metrics(runs: Sequence[_RunMetrics]) -> dict[str, float]:
    if len(runs) < 2:
        return {
            "risk_category_similarity": 0.0,
            "severity_agreement": 0.0,
            "citation_stability": 0.0,
        }
    pairs = [
        (runs[left], runs[right])
        for left in range(len(runs))
        for right in range(left + 1, len(runs))
    ]
    return {
        "risk_category_similarity": mean(
            _jaccard(set(left.categories), set(right.categories)) for left, right in pairs
        ),
        "severity_agreement": mean(
            float(left.severities == right.severities) for left, right in pairs
        ),
        "citation_stability": mean(
            _jaccard(set(left.citations), set(right.citations)) for left, right in pairs
        ),
    }


def _aggregate_metrics(results: Sequence[EvaluationResult]) -> dict[str, float]:
    names = (
        "risk_precision", "risk_recall", "risk_f1", "severity_accuracy", "citation_accuracy",
        "evidence_coverage", "unsupported_claim_rate",
        "risk_category_similarity", "severity_agreement", "citation_stability",
    )
    if not results:
        raise LegalEvaluationError("legal evaluation produced no results")
    return {name: mean(result.metrics[name] for result in results) for name in names}


def _ratio(numerator: int, denominator: int) -> float:
    return numerator / denominator if denominator else 0.0


def _f1(precision: float, recall: float) -> float:
    return 2 * precision * recall / (precision + recall) if precision + recall else 0.0


def _jaccard(left: set[str], right: set[str]) -> float:
    if not left and not right:
        return 1.0
    return len(left & right) / len(left | right)
