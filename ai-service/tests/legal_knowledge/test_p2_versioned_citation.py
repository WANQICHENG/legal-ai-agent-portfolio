from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.agent_core.citation_builder import (
    build_legal_citation,
    build_legal_citation_sources,
)
from app.agent_core.citation_validator import (
    LegalCitationValidationError,
    validate_legal_citation,
)
from app.agent_core.schemas import LegalEvidence, LegalEvidenceEntry

CONTENT_HASH = "0ac6648013b54a3bc174516a4c4a12216053afd666168e6e207f6b3182c26b1b"


def versioned_entry() -> LegalEvidenceEntry:
    return LegalEvidenceEntry(
        evidence_id="L1",
        evidence=LegalEvidence(
            article_id="civil-code-article-509",
            document_id="civil-code-contract-document-sample-v1",
            document_version="1.0",
            law_name="中华人民共和国民法典",
            article_number="第五百零九条",
            content="当事人应当按照约定全面履行自己的义务。",
            category="contract",
            status="active",
            effective_date="2021-01-01",
            source="sample-only fixture",
            source_url=(
                "https://example.invalid/legal/"
                "civil-code-contract-sample-v1#article-509"
            ),
            content_hash=CONTENT_HASH,
            score=0.95,
        ),
    )


def legacy_entry() -> LegalEvidenceEntry:
    return LegalEvidenceEntry(
        evidence_id="L1",
        evidence=LegalEvidence(
            article_id="legacy-article",
            law_name="示例法律",
            article_number="第一条",
            content="示例条文。",
            category="contract",
            status="active",
            effective_date="2021-01-01",
            source="legacy-source",
            score=0.8,
        ),
    )


def test_versioned_citation_binds_article_version_source_and_hash() -> None:
    citation = build_legal_citation(versioned_entry())

    assert citation.citation_id == "LC1"
    assert citation.evidence_id == "L1"
    assert citation.article_id == "civil-code-article-509"
    assert citation.version == "1.0"
    assert citation.source_url and citation.source_url.endswith("#article-509")
    assert citation.content_hash == CONTENT_HASH
    validate_legal_citation(citation, [versioned_entry()])


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("article_id", "forged-article"),
        ("version", "2.0"),
        ("source_url", "https://example.invalid/legal/forged"),
        ("content_hash", "f" * 64),
    ],
)
def test_versioned_citation_rejects_forged_binding(
    field: str,
    value: str,
) -> None:
    citation = build_legal_citation(versioned_entry()).model_copy(
        update={field: value}
    )

    with pytest.raises(
        LegalCitationValidationError,
        match=field,
    ):
        validate_legal_citation(citation, [versioned_entry()])


def test_versioned_source_contains_metadata_but_not_legal_content() -> None:
    source = build_legal_citation_sources(
        [build_legal_citation(versioned_entry())]
    )[0]

    assert source["version"] == "1.0"
    assert source["source_url"].startswith("https://")
    assert source["content_hash"] == CONTENT_HASH
    assert "content" not in source


def test_legacy_l_and_lc_identifiers_and_source_shape_remain_compatible() -> None:
    citation = build_legal_citation(legacy_entry())
    source = build_legal_citation_sources([citation])[0]

    assert citation.evidence_id == "L1"
    assert citation.citation_id == "LC1"
    assert "version" not in source
    assert "source_url" not in source
    assert "content_hash" not in source


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("document_version", "latest"),
        ("source_url", "relative/path"),
        ("content_hash", "not-a-hash"),
    ],
)
def test_invalid_evidence_provenance_is_rejected(
    field: str,
    value: str,
) -> None:
    payload = versioned_entry().evidence.model_dump()
    payload[field] = value

    with pytest.raises(ValidationError):
        LegalEvidence.model_validate(payload)
