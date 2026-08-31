"""Content-independent legal Citation integrity evaluation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence


REQUIRED_CITATION_FIELDS = (
    "law_name",
    "article_number",
    "version",
    "source_url",
    "content_hash",
)


@dataclass(frozen=True, slots=True)
class LegalCitationMetrics:
    citation_integrity: float
    authority_accuracy: float
    version_accuracy: float
    source_accuracy: float
    hash_accuracy: float

    def to_dict(self) -> dict[str, float]:
        return {
            "citation_integrity": self.citation_integrity,
            "authority_accuracy": self.authority_accuracy,
            "version_accuracy": self.version_accuracy,
            "source_accuracy": self.source_accuracy,
            "hash_accuracy": self.hash_accuracy,
        }


def score_legal_citations(
    citations: Sequence[Mapping[str, Any]],
    knowledge_articles: Mapping[str, Mapping[str, Any]],
) -> LegalCitationMetrics:
    """Validate citations against the trusted, versioned knowledge universe."""

    checks = [
        _citation_checks(citation, knowledge_articles)
        for citation in citations
    ]
    return LegalCitationMetrics(
        citation_integrity=_average(check["integrity"] for check in checks),
        authority_accuracy=_average(check["authority"] for check in checks),
        version_accuracy=_average(check["version"] for check in checks),
        source_accuracy=_average(check["source"] for check in checks),
        hash_accuracy=_average(check["hash"] for check in checks),
    )


def _citation_checks(
    citation: Mapping[str, Any],
    knowledge_articles: Mapping[str, Mapping[str, Any]],
) -> dict[str, float]:
    article_id = _text(citation, "article_id")
    article = knowledge_articles.get(article_id)
    required = all(_text(citation, field) for field in REQUIRED_CITATION_FIELDS)
    if article is None:
        return {
            name: 0.0
            for name in ("integrity", "authority", "version", "source", "hash")
        }
    authority = (
        _text(citation, "law_name") == _text(article, "law_name")
        and _text(citation, "article_number") == _text(article, "article_number")
    )
    version = _text(citation, "version") == _text(article, "version")
    source = _text(citation, "source_url") == _text(article, "source_url")
    content_hash = _text(citation, "content_hash") == _text(article, "content_hash")
    return {
        "integrity": float(required and authority and version and source and content_hash),
        "authority": float(authority),
        "version": float(version),
        "source": float(source),
        "hash": float(content_hash),
    }


def _text(value: Mapping[str, Any], field: str) -> str:
    candidate = value.get(field)
    return candidate.strip() if isinstance(candidate, str) else ""


def _average(values: Any) -> float:
    collected = tuple(values)
    return sum(collected) / len(collected) if collected else 0.0
