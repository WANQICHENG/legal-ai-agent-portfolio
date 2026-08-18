"""Shared citation source assembly from trusted ContractEvidence objects."""

from __future__ import annotations

from typing import Any

from app.schemas.evidence import ContractEvidence


def build_sources(evidence: list[ContractEvidence]) -> list[dict[str, Any]]:
    """Aggregate cited chunks; model-owned fields never enter source metadata."""

    sources: list[dict[str, Any]] = []
    seen: set[tuple[str, str, int | None, int]] = set()
    for item in evidence:
        identity = (item.document_id, item.filename, item.page, item.chunk_index)
        if identity in seen:
            continue
        seen.add(identity)
        sources.append(
            {
                "document_id": item.document_id,
                "filename": item.filename,
                "page": item.page,
                "chunk_index": item.chunk_index,
            }
        )
    return sources
