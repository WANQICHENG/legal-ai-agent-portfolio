"""Explicit real-service CLI for Agent Evaluation v1."""

from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

from app.agent_core.report_adapter import AgentReportAdapter
from app.agent_core.runner import AgentCoreRunner
from app.core.config import get_settings
from app.evaluation.loader import load_eval_cases
from app.evaluation.reporter import render_terminal_summary, write_json_report
from app.evaluation.runner import (
    AgentCoreEvaluationEngine,
    AgentEvalRunner,
    LegacyEvaluationEngine,
)
from app.rag.embeddings import get_embedding_model
from app.rag.retriever import DocumentRetriever
from app.rag.vector_store import ChromaVectorStore
from app.services.llm_service import LLMService
from app.skill.loader import load_skill_definition


AI_SERVICE_ROOT = Path(__file__).resolve().parents[1]
REPOSITORY_ROOT = AI_SERVICE_ROOT.parent
DEFAULT_GOLD_DIR = AI_SERVICE_ROOT / "evals" / "gold"
COMMERCIAL_REVIEW_DEFINITION = (
    AI_SERVICE_ROOT
    / "app"
    / "skill_definitions"
    / "claude_for_legal_zh"
    / "commercial-legal__review.md"
)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run deterministic Agent Evaluation v1")
    parser.add_argument("--engine", choices=("agent", "legacy"), required=True)
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--case", help="Run one Gold case_id")
    selection.add_argument("--all", action="store_true", help="Run every Gold case")
    parser.add_argument("--gold-dir", type=Path, default=DEFAULT_GOLD_DIR)
    parser.add_argument("--output", type=Path)
    return parser


async def _run(args: argparse.Namespace) -> int:
    cases = load_eval_cases(args.gold_dir)
    if args.case:
        cases = [case for case in cases if case.case_id == args.case]
        if not cases:
            raise SystemExit(f"Unknown Gold case: {args.case}")

    settings = get_settings()
    store = ChromaVectorStore(settings.vector_db_path, get_embedding_model())
    retriever = DocumentRetriever(store)
    llm_service = LLMService(settings)
    if args.engine == "agent":
        engine = AgentCoreEvaluationEngine(
            AgentCoreRunner.from_services(
                retriever=retriever,
                llm_service=llm_service,
            ),
            AgentReportAdapter(),
        )
    else:
        definition = load_skill_definition(COMMERCIAL_REVIEW_DEFINITION)
        engine = LegacyEvaluationEngine(
            retriever,
            llm_service,
            {definition.name: definition},
        )

    result = await AgentEvalRunner(
        engine,
        repository_root=REPOSITORY_ROOT,
    ).run(cases)
    print(render_terminal_summary(result))
    if args.output is not None:
        write_json_report(result, args.output)
        print(f"\nJSON report: {args.output}")
    return 0


def main() -> None:
    args = _parser().parse_args()
    raise SystemExit(asyncio.run(_run(args)))


if __name__ == "__main__":
    main()
