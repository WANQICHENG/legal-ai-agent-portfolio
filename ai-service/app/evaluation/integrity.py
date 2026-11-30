"""Gold-independent structural and document-scope citation checks."""

from __future__ import annotations

from typing import Literal

from app.evaluation.schemas import EvalCase
from app.schemas.evidence import ContractEvidence


IntegrityReason = Literal[
    "wrong_document",
    "blank_filename",
    "blank_quote",
    "invalid_page",
    "invalid_chunk_index",
]


def citation_integrity_reasons(
    case: EvalCase,
    evidence: ContractEvidence,
) -> list[IntegrityReason]:
    """Return deterministic failures without consulting Gold risk annotations."""

    reasons: list[IntegrityReason] = []
    if evidence.document_id != case.document.document_id:
        reasons.append("wrong_document")
    if not evidence.filename.strip():
        reasons.append("blank_filename")
    if not evidence.quote.strip():
        reasons.append("blank_quote")
    if evidence.page is not None and (
        isinstance(evidence.page, bool) or evidence.page <= 0
    ):
        reasons.append("invalid_page")
    if isinstance(evidence.chunk_index, bool) or evidence.chunk_index < 0:
        reasons.append("invalid_chunk_index")
    return reasons
