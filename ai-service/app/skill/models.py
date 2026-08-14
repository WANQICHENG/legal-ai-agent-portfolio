"""Data models for external Markdown skill definitions."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SkillDefinition:
    """Declarative skill metadata and Markdown instructions."""

    name: str
    description: str
    content: str

