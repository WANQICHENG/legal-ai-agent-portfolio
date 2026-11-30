"""Versioned, content-only models for public legal knowledge records."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import StrEnum


class LegalDocumentStatus(StrEnum):
    EFFECTIVE = "EFFECTIVE"
    AMENDED = "AMENDED"
    REPEALED = "REPEALED"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True, slots=True)
class LegalDocument:
    id: str
    title: str
    document_type: str
    document_number: str
    issuing_authority: str
    jurisdiction: str
    promulgation_date: str
    effective_date: str
    expiry_date: str | None
    status: LegalDocumentStatus
    source_url: str
    source_snapshot: str
    content_hash: str
    version: str

    def to_dict(self) -> dict[str, str | None]:
        payload = asdict(self)
        payload["status"] = self.status.value
        return payload


@dataclass(frozen=True, slots=True)
class LegalArticle:
    id: str
    document_id: str
    law_name: str
    article_number: str
    article_title: str
    content: str
    category: str
    status: str
    effective_date: str
    version: str
    content_hash: str
    source_url: str
    source: str

    @property
    def title(self) -> str:
        """Backward-compatible name used by the existing index text adapter."""

        return self.article_title

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class LegalDatasetBundle:
    """Validated documents and articles ready for a future index stage."""

    documents: tuple[LegalDocument, ...]
    articles: tuple[LegalArticle, ...]
