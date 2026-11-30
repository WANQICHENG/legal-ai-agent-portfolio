"""Fail-closed validation for legal citations and their trusted evidence source."""

from __future__ import annotations

from app.agent_core.schemas import LegalCitation, LegalEvidenceEntry


class LegalCitationValidationError(ValueError):
    """Raised when a citation does not exactly match retriever-owned evidence."""


def validate_legal_citation(
    citation: LegalCitation,
    legal_evidence: list[LegalEvidenceEntry],
) -> None:
    evidence_map = {entry.evidence_id: entry.evidence for entry in legal_evidence}
    evidence = evidence_map.get(citation.evidence_id)
    if evidence is None:
        raise LegalCitationValidationError(
            "legal citation evidence_id does not exist"
        )

    expected = {
        "article_id": evidence.article_id,
        "law_name": evidence.law_name,
        "article_number": evidence.article_number,
        "status": evidence.status,
        "effective_date": evidence.effective_date,
        "source": evidence.source,
        "version": evidence.document_version,
        "source_url": evidence.source_url,
        "content_hash": evidence.content_hash,
    }
    for field, expected_value in expected.items():
        if getattr(citation, field) != expected_value:
            raise LegalCitationValidationError(
                f"legal citation {field} does not match evidence"
            )


def validate_legal_citations(
    citations: list[LegalCitation],
    legal_evidence: list[LegalEvidenceEntry],
) -> None:
    seen: set[str] = set()
    for citation in citations:
        if citation.citation_id in seen:
            raise LegalCitationValidationError(
                "duplicate legal citation_id"
            )
        seen.add(citation.citation_id)
        validate_legal_citation(citation, legal_evidence)
