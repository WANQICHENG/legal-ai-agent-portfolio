"""JSON loaders for local declarative Legal Skill templates."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .models import LegalSkill
from .validator import validate_skill


PACKAGE_ROOT = Path(__file__).resolve().parent
DATASETS_ROOT = PACKAGE_ROOT / "datasets"


class LegalSkillLoadError(ValueError):
    """Raised when a Skill JSON file cannot be read or decoded."""


def load_skill(path: str | Path) -> LegalSkill:
    skill_path = _validated_json_path(path)
    try:
        payload = json.loads(skill_path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise LegalSkillLoadError(
            f"cannot read legal skill file: {skill_path.name}"
        ) from exc
    except json.JSONDecodeError as exc:
        raise LegalSkillLoadError(
            f"invalid JSON in legal skill file: {skill_path.name}"
        ) from exc
    if not isinstance(payload, dict):
        raise LegalSkillLoadError(
            f"legal skill file must contain an object: {skill_path.name}"
        )
    return validate_skill(payload)


def load_skills(directory: str | Path = DATASETS_ROOT) -> tuple[LegalSkill, ...]:
    skill_directory = Path(directory)
    try:
        paths = sorted(skill_directory.glob("*.json"))
    except OSError as exc:
        raise LegalSkillLoadError(
            f"cannot list legal skill directory: {skill_directory.name}"
        ) from exc
    if not paths:
        raise LegalSkillLoadError("legal skill directory contains no JSON files")
    return tuple(load_skill(path) for path in paths)


def _validated_json_path(path: str | Path) -> Path:
    skill_path = Path(path)
    if skill_path.suffix.lower() != ".json":
        raise LegalSkillLoadError("legal skill file must use .json")
    return skill_path
