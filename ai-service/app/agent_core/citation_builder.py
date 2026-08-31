"""Build legal citations exclusively from trusted LegalEvidence entries."""

from __future__ import annotations

from typing import Any

from app.agent_core.citation_validator import validate_legal_citation
from app.agent_core.schemas import LegalCitation, LegalEvidenceEntry


def build_legal_citation(entry: LegalEvidenceEntry) -> LegalCitation:
    """Create one stable citation without allowing model-owned metadata."""

    citation = LegalCitation(
        citation_id=f"LC{entry.evidence_id[1:]}",
        evidence_id=entry.evidence_id,
        article_id=entry.evidence.article_id,
        law_name=entry.evidence.law_name,
        article_number=entry.evidence.article_number,
        status=entry.evidence.status,
        effective_date=entry.evidence.effective_date,
        source=entry.evidence.source,
        version=entry.evidence.document_version,
        source_url=entry.evidence.source_url,
        content_hash=entry.evidence.content_hash,
    )
    validate_legal_citation(citation, [entry])
    return citation


def build_legal_citations(
    entries: list[LegalEvidenceEntry],
) -> list[LegalCitation]:
    return [build_legal_citation(entry) for entry in entries]


def build_legal_citation_sources(
    citations: list[LegalCitation],
) -> list[dict[str, Any]]:
    """Serialize safe report-level metadata; never include article content."""

    sources: list[dict[str, Any]] = []
    seen: set[str] = set()
    for citation in citations:
        if citation.citation_id in seen:
            continue
        seen.add(citation.citation_id)
        sources.append(citation.model_dump(exclude_none=True))
    return sources
