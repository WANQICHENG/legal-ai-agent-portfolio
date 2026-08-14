"""Safe loader for local Markdown Legal Skill definitions."""

from pathlib import Path
from typing import Any

import yaml

from app.skill.models import SkillDefinition


class SkillDefinitionLoadError(ValueError):
    """Raised when a Markdown skill definition is malformed."""


def load_skill_definition(path: str | Path) -> SkillDefinition:
    """Load one UTF-8 Markdown file containing YAML front matter."""
    definition_path = Path(path)
    if definition_path.suffix.lower() != ".md":
        raise SkillDefinitionLoadError("Skill definition must be a Markdown file")

    try:
        raw_content = definition_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise SkillDefinitionLoadError(
            f"Unable to read skill definition: {definition_path}"
        ) from exc

    metadata, content = _parse_front_matter(raw_content)
    name = _required_string(metadata, "name")
    description = _required_string(metadata, "description")
    return SkillDefinition(
        name=name,
        description=description,
        content=content.strip(),
    )


def _parse_front_matter(raw_content: str) -> tuple[dict[str, Any], str]:
    lines = raw_content.lstrip("\ufeff").splitlines()
    if not lines or lines[0].strip() != "---":
        raise SkillDefinitionLoadError("Missing YAML front matter")

    try:
        closing_index = next(
            index
            for index, line in enumerate(lines[1:], start=1)
            if line.strip() == "---"
        )
    except StopIteration as exc:
        raise SkillDefinitionLoadError("YAML front matter is not closed") from exc

    try:
        metadata = yaml.safe_load("\n".join(lines[1:closing_index])) or {}
    except yaml.YAMLError as exc:
        raise SkillDefinitionLoadError("Invalid YAML front matter") from exc
    if not isinstance(metadata, dict):
        raise SkillDefinitionLoadError("YAML front matter must be a mapping")

    content = "\n".join(lines[closing_index + 1 :])
    return metadata, content


def _required_string(metadata: dict[str, Any], key: str) -> str:
    value = metadata.get(key)
    if not isinstance(value, str) or not value.strip():
        raise SkillDefinitionLoadError(
            f"Skill definition metadata '{key}' must be a non-empty string"
        )
    return value.strip()

