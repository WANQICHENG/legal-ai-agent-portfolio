"""Strict JSON loader for scene-level Skill definitions."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .scene_definition import SkillDefinition, SkillStatus


SCENE_SKILLS_ROOT = Path(__file__).resolve().parent / "datasets" / "scene_skills"
_FIELDS = frozenset(
    {
        "skill_id",
        "name",
        "version",
        "description",
        "status",
        "contract_types",
        "review_dimensions",
        "risk_taxonomy",
        "legal_scope",
        "workflow_template",
        "output_schema",
    }
)


class SkillDefinitionLoadError(ValueError):
    """Raised when a scene-level Skill JSON file cannot be loaded."""


def load_skill_definition(path: str | Path) -> SkillDefinition:
    skill_path = Path(path)
    if skill_path.suffix.lower() != ".json":
        raise SkillDefinitionLoadError("Skill definition file must use .json")
    try:
        payload = json.loads(skill_path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise SkillDefinitionLoadError(
            f"cannot read Skill definition: {skill_path.name}"
        ) from exc
    except json.JSONDecodeError as exc:
        raise SkillDefinitionLoadError(
            f"invalid JSON in Skill definition: {skill_path.name}"
        ) from exc
    if not isinstance(payload, dict):
        raise SkillDefinitionLoadError("Skill definition must be an object")
    missing = sorted(_FIELDS - set(payload))
    extra = sorted(set(payload) - _FIELDS)
    if missing:
        raise SkillDefinitionLoadError(
            f"Skill definition missing fields: {', '.join(missing)}"
        )
    if extra:
        raise SkillDefinitionLoadError(
            f"Skill definition has unsupported fields: {', '.join(extra)}"
        )
    return _from_payload(payload)


def load_skill_definitions(
    directory: str | Path = SCENE_SKILLS_ROOT,
) -> tuple[SkillDefinition, ...]:
    paths = sorted(Path(directory).glob("*.json"))
    if not paths:
        raise SkillDefinitionLoadError("Skill definition directory is empty")
    return tuple(load_skill_definition(path) for path in paths)


def _from_payload(payload: dict[str, Any]) -> SkillDefinition:
    try:
        status = SkillStatus(payload["status"])
    except (TypeError, ValueError) as exc:
        raise SkillDefinitionLoadError(
            "Skill definition status must be DRAFT, ACTIVE, or DEPRECATED"
        ) from exc
    array_fields = (
        "contract_types",
        "review_dimensions",
        "risk_taxonomy",
        "legal_scope",
    )
    arrays: dict[str, tuple[str, ...]] = {}
    for field in array_fields:
        value = payload[field]
        if not isinstance(value, list):
            raise SkillDefinitionLoadError(f"{field} must be an array")
        arrays[field] = tuple(value)
    return SkillDefinition(
        skill_id=payload["skill_id"],
        name=payload["name"],
        version=payload["version"],
        description=payload["description"],
        status=status,
        workflow_template=payload["workflow_template"],
        output_schema=payload["output_schema"],
        **arrays,
    )
