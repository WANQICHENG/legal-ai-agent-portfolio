"""Strict, content-free models for legal-aware retrieval."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum
import re
from typing import Mapping


class LegalIntent(StrEnum):
    PAYMENT = "payment"
    BREACH = "breach"
    TERMINATION = "termination"
    LIABILITY = "liability"
    CONFIDENTIALITY = "confidentiality"
    IP = "ip"
    DATA_PROTECTION = "data_protection"


@dataclass(frozen=True, slots=True)
class LegalRetrievalQuery:
    query_text: str
    legal_intent: LegalIntent | str | None = None
    risk_category: str | None = None
    contract_type: str | None = None
    law_scope: tuple[str, ...] = ()
    effective_date: str | None = None
    top_k: int = 5

    def __post_init__(self) -> None:
        query = self.query_text.strip()
        if not query:
            raise ValueError("legal retrieval query_text must not be blank")
        object.__setattr__(self, "query_text", query)
        if isinstance(self.top_k, bool) or not isinstance(self.top_k, int):
            raise ValueError("legal retrieval top_k must be an integer")
        if not 1 <= self.top_k <= 50:
            raise ValueError("legal retrieval top_k must be between 1 and 50")
        if self.legal_intent is not None:
            object.__setattr__(
                self,
                "legal_intent",
                LegalIntent(str(self.legal_intent).strip()),
            )
        for field_name in ("risk_category", "contract_type"):
            value = getattr(self, field_name)
            if value is not None:
                normalized = value.strip()
                if not normalized:
                    raise ValueError(f"{field_name} must not be blank")
                object.__setattr__(self, field_name, normalized)
        normalized_scope = tuple(
            value.strip() for value in self.law_scope if value.strip()
        )
        if len(normalized_scope) != len(self.law_scope):
            raise ValueError("law_scope must contain non-blank law names")
        object.__setattr__(self, "law_scope", normalized_scope)
        if self.effective_date is not None:
            try:
                date.fromisoformat(self.effective_date)
            except ValueError as exc:
                raise ValueError("effective_date must use YYYY-MM-DD") from exc


@dataclass(frozen=True, slots=True)
class LegalProvenance:
    article_id: str
    document_id: str
    version: str
    content_hash: str
    source_url: str

    def __post_init__(self) -> None:
        values = (self.article_id, self.document_id, self.version)
        if any(not value.strip() for value in values):
            raise ValueError("legal provenance identifiers must not be blank")
        if re.fullmatch(r"[0-9a-f]{64}", self.content_hash) is None:
            raise ValueError("legal provenance content_hash is invalid")
        if not self.source_url.startswith(("http://", "https://")):
            raise ValueError("legal provenance source_url is invalid")


@dataclass(frozen=True, slots=True)
class LegalRetrievalResult:
    article_id: str
    document_id: str
    score: float
    metadata: Mapping[str, str]
    provenance: LegalProvenance

    def __post_init__(self) -> None:
        if self.article_id != self.provenance.article_id:
            raise ValueError("retrieval article_id provenance mismatch")
        if self.document_id != self.provenance.document_id:
            raise ValueError("retrieval document_id provenance mismatch")
        if not 0.0 <= self.score <= 1.0:
            raise ValueError("legal retrieval score must be between 0 and 1")
        expected = {
            "article_id": self.provenance.article_id,
            "document_id": self.provenance.document_id,
            "version": self.provenance.version,
            "content_hash": self.provenance.content_hash,
            "source_url": self.provenance.source_url,
        }
        if any(
            self.metadata.get(field) != value
            for field, value in expected.items()
        ):
            raise ValueError("legal retrieval metadata provenance mismatch")


@dataclass(frozen=True, slots=True)
class LegalRetrievalConfig:
    semantic_weight: float = 0.6
    keyword_weight: float = 0.2
    metadata_weight: float = 0.2
    candidate_multiplier: int = 4
    default_status: str = "active"
    source_authority_markers: tuple[str, ...] = field(
        default=("gov.cn", "npc.gov.cn"),
    )

    def __post_init__(self) -> None:
        weights = (
            self.semantic_weight,
            self.keyword_weight,
            self.metadata_weight,
        )
        if any(weight < 0 for weight in weights):
            raise ValueError("legal retrieval weights must be non-negative")
        if abs(sum(weights) - 1.0) > 1e-9:
            raise ValueError("legal retrieval weights must total 1.0")
        if self.candidate_multiplier < 1:
            raise ValueError("candidate_multiplier must be positive")
