"""Fail-soft retrieval from the isolated legal_laws knowledge collection."""

from __future__ import annotations

import logging
from typing import Any, Protocol

from starlette.concurrency import run_in_threadpool

from app.agent_core.errors import AgentEvidenceError
from app.agent_core.schemas import LegalEvidence, LegalEvidenceEntry
from app.agent_core.state import AgentState
from app.agent_core.tracing import NodeTrace, elapsed_ms, trace_started
from legal_knowledge.retriever import LegalArticleResult
from legal_skills.professional_policy import law_names_for_scope

logger = logging.getLogger(__name__)


class LegalSearchRetriever(Protocol):
    def search(
        self,
        query: str,
        top_k: int = 5,
        *,
        category: str | None = None,
        status: str | None = None,
        law_scope: tuple[str, ...] = (),
    ) -> list[LegalArticleResult]: ...


class LegalRetrievalNode:
    def __init__(self, retriever: LegalSearchRetriever, *, top_k: int = 5) -> None:
        if top_k <= 0:
            raise ValueError("legal retrieval top_k must be positive")
        self._retriever = retriever
        self._top_k = top_k

    async def retrieve(self, state: AgentState) -> dict[str, Any]:
        started_at = trace_started()
        if state["legal_retrieval_attempted"]:
            return {
                "node_trace": [
                    *state["node_trace"],
                    NodeTrace(
                        node="legal_retrieval",
                        status="skipped",
                        duration_ms=elapsed_ms(started_at),
                        summary="already_attempted=true",
                    ),
                ]
            }

        plan = state["plan"]
        if plan is None:
            raise AgentEvidenceError("legal retrieval requires an AgentPlan")
        policy = state["runtime"].professional_policy
        review_policy = state["runtime"].review_execution_policy
        professional_dimensions = (
            " ".join(review_policy.effective_review_dimensions)
            if review_policy is not None
            else " ".join(policy.review_dimensions) if policy is not None else ""
        )
        query = " ".join(
            (
                state["question"],
                " ".join(item.value for item in plan.review_scope),
                professional_dimensions,
            )
        ).strip()
        try:
            search_kwargs: dict[str, Any] = {
                "category": "contract",
                "status": "active",
            }
            if review_policy is not None:
                search_kwargs["law_scope"] = law_names_for_scope(
                    review_policy.legal_scope
                )
            elif policy is not None:
                search_kwargs["law_scope"] = law_names_for_scope(
                    policy.legal_retrieval_scope
                )
            results = await run_in_threadpool(
                self._retriever.search,
                query,
                self._top_k,
                **search_kwargs,
            )
            evidence = [_legal_entry(index, result) for index, result in enumerate(results, 1)]
        except Exception as exc:
            logger.warning(
                "Legal retrieval degraded (run_id=%s, exception_class=%s)",
                state["runtime"].run_id,
                type(exc).__name__,
            )
            return {
                "legal_evidence": [],
                "legal_retrieval_attempted": True,
                "node_trace": [
                    *state["node_trace"],
                    NodeTrace(
                        node="legal_retrieval",
                        status="degraded",
                        duration_ms=elapsed_ms(started_at),
                        summary="result_count=0, fallback=contract_only",
                    ),
                ],
            }

        return {
            "legal_evidence": evidence,
            "legal_retrieval_attempted": True,
            "node_trace": [
                *state["node_trace"],
                NodeTrace(
                    node="legal_retrieval",
                    status="success",
                    duration_ms=elapsed_ms(started_at),
                    summary=f"result_count={len(evidence)}",
                ),
            ],
        }


def _legal_entry(sequence: int, result: LegalArticleResult) -> LegalEvidenceEntry:
    metadata = result.metadata
    return LegalEvidenceEntry(
        evidence_id=f"L{sequence}",
        evidence=LegalEvidence(
            article_id=result.article_id,
            document_id=_optional_metadata(metadata, "document_id"),
            document_version=_optional_metadata(metadata, "version"),
            law_name=result.law_name,
            article_number=result.article_number,
            content=result.content,
            category=str(metadata.get("category") or "contract"),
            status=str(metadata.get("status") or "unknown"),
            effective_date=str(metadata.get("effective_date") or "unknown"),
            source=str(metadata.get("source") or "unknown"),
            source_url=_optional_metadata(metadata, "source_url"),
            content_hash=_optional_metadata(metadata, "content_hash"),
            score=result.score,
        ),
    )


def _optional_metadata(metadata: dict[str, str], field: str) -> str | None:
    value = str(metadata.get(field) or "").strip()
    return value or None
