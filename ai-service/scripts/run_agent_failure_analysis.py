"""One-case real Agent Core diagnostic CLI for Phase 2.1A."""

from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

from app.core.config import get_settings
from app.evaluation.agent_diagnostics import (
    AgentDiagnosticRunner,
    render_payment_diagnostic,
    write_diagnostic_json,
)
from app.evaluation.loader import load_eval_cases
from app.rag.embeddings import get_embedding_model
from app.rag.retriever import DocumentRetriever
from app.rag.vector_store import ChromaVectorStore
from app.services.llm_service import LLMService

AI_SERVICE_ROOT = Path(__file__).resolve().parents[1]
GOLD_PATH = AI_SERVICE_ROOT / "evals" / "gold" / "citation_v1_gold_contract.json"
ALLOWED_CASE_ID = "citation-v1-gold-contract"
ALLOWED_DOCUMENT_ID = "a48e95df-8db3-458c-a2eb-87b6458f0801"
ALLOWED_USER_ID = 1


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description="Run PAYMENT_001 failure analysis")
    result.add_argument("--case", choices=(ALLOWED_CASE_ID,), required=True)
    result.add_argument("--output", type=Path)
    return result


async def run(args: argparse.Namespace) -> int:
    case = load_eval_cases(GOLD_PATH)[0]
    if (
        case.case_id != args.case
        or case.document.document_id != ALLOWED_DOCUMENT_ID
        or case.user_id != ALLOWED_USER_ID
    ):
        raise SystemExit("Phase 2.1A Gold scope does not match the allowed contract")

    settings = get_settings()
    retriever = DocumentRetriever(
        ChromaVectorStore(settings.vector_db_path, get_embedding_model())
    )
    diagnostic = await AgentDiagnosticRunner.from_services(
        retriever=retriever,
        llm_service=LLMService(settings),
    ).run(case)
    print(render_payment_diagnostic(diagnostic))
    if args.output is not None:
        write_diagnostic_json(diagnostic, args.output)
        print(f"\nJSON diagnostic: {args.output}")
    return 0


def main() -> None:
    raise SystemExit(asyncio.run(run(parser().parse_args())))


if __name__ == "__main__":
    main()
