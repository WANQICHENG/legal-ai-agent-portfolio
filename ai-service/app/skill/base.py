"""Base contract for future legal skills."""

from abc import ABC, abstractmethod
from typing import Any


class LegalSkill(ABC):
    """Stable interface implemented by every Legal Skill."""

    name: str
    description: str

    @abstractmethod
    def execute(self, **kwargs: Any) -> dict[str, Any]:
        """Execute the skill and return a structured result."""
        raise NotImplementedError

