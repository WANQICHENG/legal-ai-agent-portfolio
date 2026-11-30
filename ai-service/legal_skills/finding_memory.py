"""Verified Finding memory metadata allowed at the execution boundary."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID


REUSABLE_FINDING_STATUSES = frozenset({"VERIFIED", "CONFIRMED"})
MAX_MEMORY_FINDINGS = 50
MAX_MEMORY_REFERENCES = 20


class FindingMemoryValidationError(ValueError):
    """Raised when external Finding memory exceeds the safe schema."""


@dataclass(frozen=True, slots=True)
class FindingMemoryItem:
    finding_id: str
    risk_category: str
    severity: str
    status: str
    evidence_references: tuple[str, ...]
    legal_citation_references: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        try:
            UUID(self.finding_id)
        except (TypeError, ValueError, AttributeError) as exc:
            raise FindingMemoryValidationError("finding_id must be a UUID") from exc
        for name in ("risk_category", "severity", "status"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise FindingMemoryValidationError(f"{name} must be non-blank")
        if self.status not in REUSABLE_FINDING_STATUSES:
            raise FindingMemoryValidationError("finding status is not reusable")
        _validate_references("evidence_references", self.evidence_references)
        _validate_references(
            "legal_citation_references",
            self.legal_citation_references,
        )
        if not self.evidence_references:
            raise FindingMemoryValidationError(
                "verified finding requires evidence references"
            )

    def to_dict(self) -> dict[str, object]:
        return {
            "finding_id": self.finding_id,
            "risk_category": self.risk_category,
            "severity": self.severity,
            "status": self.status,
            "evidence_references": list(self.evidence_references),
            "legal_citation_references": list(
                self.legal_citation_references
            ),
        }


@dataclass(frozen=True, slots=True)
class FindingMemoryContext:
    verified_findings: tuple[FindingMemoryItem, ...] = ()

    def __post_init__(self) -> None:
        if len(self.verified_findings) > MAX_MEMORY_FINDINGS:
            raise FindingMemoryValidationError("too many memory findings")
        if not all(
            isinstance(item, FindingMemoryItem)
            for item in self.verified_findings
        ):
            raise FindingMemoryValidationError("invalid memory finding")
        finding_ids = [item.finding_id for item in self.verified_findings]
        if len(finding_ids) != len(set(finding_ids)):
            raise FindingMemoryValidationError("duplicate memory finding")

    def to_dict(self) -> dict[str, object]:
        return {
            "verified_findings": [
                item.to_dict() for item in self.verified_findings
            ]
        }


def _validate_references(name: str, values: tuple[str, ...]) -> None:
    if not isinstance(values, tuple):
        raise FindingMemoryValidationError(f"{name} must be a tuple")
    if len(values) > MAX_MEMORY_REFERENCES:
        raise FindingMemoryValidationError(f"too many {name}")
    if any(
        not isinstance(value, str)
        or not value.strip()
        or len(value) > 512
        for value in values
    ):
        raise FindingMemoryValidationError(f"invalid {name}")
    if len(values) != len(set(values)):
        raise FindingMemoryValidationError(f"duplicate {name}")
