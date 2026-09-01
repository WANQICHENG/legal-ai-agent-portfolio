#!/usr/bin/env python3
"""Deterministic evaluation of Review Mode resolution and policy composition."""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import sys
from typing import Any


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
AI_SERVICE_ROOT = REPOSITORY_ROOT / "ai-service"
for import_root in (REPOSITORY_ROOT, AI_SERVICE_ROOT):
    if str(import_root) not in sys.path:
        sys.path.insert(0, str(import_root))

from legal_skills.resolver import SkillResolver  # noqa: E402
from legal_skills.review_mode import (  # noqa: E402
    DEFAULT_REVIEW_MODE_RESOLVER,
    ReviewModeResolutionError,
)
from legal_skills.scene_loader import load_skill_definitions  # noqa: E402
from legal_skills.scene_registry import SkillRegistry  # noqa: E402


class ReviewModeEvaluationError(ValueError):
    pass


@dataclass(frozen=True)
class ReviewModeCaseResult:
    case_id: str
    resolution_score: int
    focus_scope_score: int | None
    perspective_score: int | None
    unauthorized_scope: int
    actual_outcome: str
    status: str


@dataclass(frozen=True)
class ReviewModeEvaluationReport:
    version: str
    cases: int
    passed: int
    mode_resolution_accuracy: float
    focus_scope_accuracy: float
    perspective_accuracy: float
    unauthorized_scope_rate: float
    results: tuple[ReviewModeCaseResult, ...]

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def run_review_mode_evaluation(
    dataset_path: Path,
    output_path: Path | None = None,
) -> ReviewModeEvaluationReport:
    payload = _load_dataset(dataset_path)
    registry = SkillRegistry()
    for definition in load_skill_definitions():
        registry.register(definition)
    skill_resolver = SkillResolver(registry)
    results = tuple(_evaluate(case, skill_resolver) for case in payload["cases"])
    resolved = tuple(item for item in results if item.focus_scope_score is not None)
    passed = sum(item.status == "passed" for item in results)
    report = ReviewModeEvaluationReport(
        version=str(payload["version"]),
        cases=len(results),
        passed=passed,
        mode_resolution_accuracy=(
            sum(item.resolution_score for item in results) / len(results)
        ),
        focus_scope_accuracy=(
            sum(item.focus_scope_score or 0 for item in resolved) / len(resolved)
        ),
        perspective_accuracy=(
            sum(item.perspective_score or 0 for item in resolved) / len(resolved)
        ),
        unauthorized_scope_rate=(
            sum(item.unauthorized_scope for item in resolved) / len(resolved)
        ),
        results=results,
    )
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(report.to_dict(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    return report


def _load_dataset(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ReviewModeEvaluationError("cannot load Review Mode dataset") from exc
    if not isinstance(payload, dict) or payload.get("sample_only") is not True:
        raise ReviewModeEvaluationError("dataset must be sample_only")
    cases = payload.get("cases")
    if not isinstance(cases, list) or len(cases) < 10:
        raise ReviewModeEvaluationError("dataset requires at least ten cases")
    identifiers = [case.get("case_id") for case in cases if isinstance(case, dict)]
    if len(identifiers) != len(cases) or len(set(identifiers)) != len(cases):
        raise ReviewModeEvaluationError("case_id values must be unique")
    return payload


def _evaluate(case: Any, skill_resolver: SkillResolver) -> ReviewModeCaseResult:
    if not isinstance(case, dict) or case.get("sample_only") is not True:
        raise ReviewModeEvaluationError("case must be sample_only")
    case_id = _required_string(case, "case_id")
    skill_context = skill_resolver.resolve(
        _required_string(case, "skill_id"),
        _required_string(case, "skill_version"),
    )
    expected_error = case.get("expected_error")
    try:
        resolved = DEFAULT_REVIEW_MODE_RESOLVER.resolve(
            mode_id=_required_string(case, "mode_id"),
            mode_version=_required_string(case, "mode_version"),
            skill_policy=skill_context.professional_policy,
            focus_dimensions=_optional_strings(case, "focus_dimensions"),
            custom_topics=_optional_strings(case, "custom_topics"),
        )
        combined = DEFAULT_REVIEW_MODE_RESOLVER.compose(
            skill_context.professional_policy,
            resolved,
        )
    except ReviewModeResolutionError as exc:
        resolution_score = int(exc.code.value == expected_error)
        return ReviewModeCaseResult(
            case_id=case_id,
            resolution_score=resolution_score,
            focus_scope_score=None,
            perspective_score=None,
            unauthorized_scope=0,
            actual_outcome=exc.code.value,
            status="passed" if resolution_score else "failed",
        )

    expected_dimensions = case.get("expected_effective_dimensions")
    if expected_dimensions == "ALL":
        expected = skill_context.professional_policy.review_dimensions
    elif isinstance(expected_dimensions, list):
        expected = tuple(expected_dimensions)
    else:
        raise ReviewModeEvaluationError(
            "expected_effective_dimensions must be ALL or a list"
        )
    focus_score = int(combined.effective_review_dimensions == expected)
    perspective_score = int(
        combined.perspective.value == _required_string(case, "expected_perspective")
    )
    base = skill_context.professional_policy
    unauthorized = int(
        not set(combined.effective_review_dimensions).issubset(base.review_dimensions)
        or not set(combined.effective_risk_taxonomy).issubset(base.risk_taxonomy)
        or not set(combined.contract_retrieval_scope).issubset(
            base.contract_retrieval_scope
        )
        or combined.legal_scope != base.legal_retrieval_scope
        or combined.authorized_recommendation_policy != base.recommendation_policy
    )
    resolution_score = int(expected_error is None)
    passed = resolution_score and focus_score and perspective_score and not unauthorized
    return ReviewModeCaseResult(
        case_id=case_id,
        resolution_score=resolution_score,
        focus_scope_score=focus_score,
        perspective_score=perspective_score,
        unauthorized_scope=unauthorized,
        actual_outcome="resolved",
        status="passed" if passed else "failed",
    )


def _required_string(case: dict[str, Any], field: str) -> str:
    value = case.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ReviewModeEvaluationError(f"{field} is invalid")
    return value.strip()


def _optional_strings(case: dict[str, Any], field: str) -> tuple[str, ...] | None:
    values = case.get(field)
    if values is None:
        return None
    if not isinstance(values, list) or any(not isinstance(item, str) for item in values):
        raise ReviewModeEvaluationError(f"{field} is invalid")
    return tuple(values)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run deterministic Review Mode evaluation.")
    parser.add_argument(
        "--dataset",
        type=Path,
        default=REPOSITORY_ROOT / "evaluation" / "datasets" / "review_modes" / "review_mode_cases.json",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=REPOSITORY_ROOT / "evaluation" / "reports" / "latest_review_mode.json",
    )
    args = parser.parse_args()
    try:
        report = run_review_mode_evaluation(args.dataset, args.output)
    except ReviewModeEvaluationError as exc:
        print(f"Review Mode evaluation failed safely: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    return 0 if report.passed == report.cases else 1


if __name__ == "__main__":
    raise SystemExit(main())
