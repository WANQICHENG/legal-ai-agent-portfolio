"""Deterministic P3.7 evaluation of registered scene Skill behavior."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
import sys
from typing import Any

_REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
_AI_SERVICE_ROOT = _REPOSITORY_ROOT / "ai-service"
for import_root in (_REPOSITORY_ROOT, _AI_SERVICE_ROOT):
    if str(import_root) not in sys.path:
        sys.path.insert(0, str(import_root))

from legal_skills.resolver import SkillResolver
from legal_skills.scene_loader import load_skill_definitions
from legal_skills.scene_registry import SkillRegistry


class SceneSkillBehaviorEvaluationError(ValueError):
    pass


@dataclass(frozen=True)
class SceneSkillBehaviorResult:
    case_id: str
    skill_id: str
    dimensions_score: int
    exclusions_score: int
    legal_scope_score: int
    status: str


@dataclass(frozen=True)
class SceneSkillBehaviorReport:
    version: str
    cases: int
    passed: int
    configuration_accuracy: float
    results: tuple[SceneSkillBehaviorResult, ...]

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def run_scene_skill_behavior_evaluation(
    dataset_path: Path,
    output_path: Path | None = None,
) -> SceneSkillBehaviorReport:
    payload = _load_dataset(dataset_path)
    registry = SkillRegistry()
    for definition in load_skill_definitions():
        registry.register(definition)
    resolver = SkillResolver(registry)
    results = tuple(_evaluate(case, resolver) for case in payload["cases"])
    passed = sum(item.status == "passed" for item in results)
    report = SceneSkillBehaviorReport(
        version=str(payload["version"]),
        cases=len(results),
        passed=passed,
        configuration_accuracy=passed / len(results),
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
        raise SceneSkillBehaviorEvaluationError("cannot load scene Skill behavior dataset") from exc
    if not isinstance(payload, dict) or payload.get("sample_only") is not True:
        raise SceneSkillBehaviorEvaluationError("dataset must be sample_only")
    cases = payload.get("cases")
    if not isinstance(cases, list) or len(cases) < 9:
        raise SceneSkillBehaviorEvaluationError("dataset requires at least nine cases")
    if len({case.get("case_id") for case in cases if isinstance(case, dict)}) != len(cases):
        raise SceneSkillBehaviorEvaluationError("case_id values must be unique")
    return payload


def _strings(case: dict[str, Any], field: str) -> tuple[str, ...]:
    values = case.get(field)
    if not isinstance(values, list) or not values:
        raise SceneSkillBehaviorEvaluationError(f"{field} must be non-empty")
    if any(not isinstance(value, str) or not value.strip() for value in values):
        raise SceneSkillBehaviorEvaluationError(f"{field} contains invalid values")
    return tuple(value.strip() for value in values)


def _evaluate(case: Any, resolver: SkillResolver) -> SceneSkillBehaviorResult:
    if not isinstance(case, dict) or case.get("sample_only") is not True:
        raise SceneSkillBehaviorEvaluationError("case must be sample_only")
    case_id = str(case.get("case_id") or "").strip()
    skill_id = str(case.get("skill_id") or "").strip()
    skill_version = str(case.get("skill_version") or "").strip()
    if not case_id or not skill_id or not skill_version:
        raise SceneSkillBehaviorEvaluationError("case identity is invalid")
    context = resolver.resolve(skill_id, skill_version)
    dimensions = set(context.professional_policy.review_dimensions)
    expected = set(_strings(case, "expected_review_dimensions"))
    excluded = set(_strings(case, "expected_excluded_dimensions"))
    expected_legal = _strings(case, "expected_legal_scope")
    dimension_score = int(expected.issubset(dimensions))
    exclusion_score = int(dimensions.isdisjoint(excluded))
    legal_score = int(context.professional_policy.legal_retrieval_scope == expected_legal)
    passed = dimension_score + exclusion_score + legal_score == 3
    return SceneSkillBehaviorResult(
        case_id=case_id,
        skill_id=skill_id,
        dimensions_score=dimension_score,
        exclusions_score=exclusion_score,
        legal_scope_score=legal_score,
        status="passed" if passed else "failed",
    )
