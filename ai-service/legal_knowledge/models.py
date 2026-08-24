"""Content-only models for public legal knowledge records."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True, slots=True)
class LegalArticle:
    id: str
    law_name: str
    article_number: str
    title: str
    content: str
    category: str
    status: str
    effective_date: str
    source: str

    def to_dict(self) -> dict[str, str]:
        return asdict(self)
