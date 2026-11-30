#!/usr/bin/env python3
"""CLI entry point for score and unified benchmark evaluation reports."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
AI_SERVICE_ROOT = REPOSITORY_ROOT / "ai-service"
for import_root in (REPOSITORY_ROOT, AI_SERVICE_ROOT):
    if str(import_root) not in sys.path:
        sys.path.insert(0, str(import_root))

from evaluation.n2_models import N2CaseValidationError  # noqa: E402
from evaluation.legal_eval_models import LegalEvaluationError  # noqa: E402
from evaluation.legal_eval_runner import BaselineFileAgentAdapter, LegalEvaluationRunner  # noqa: E402
from evaluation.legal_retrieval_eval import (  # noqa: E402
    LegalRetrievalEvaluationError,
    run_legal_retrieval_evaluation,
)
from evaluation.legal_agent_benchmark import (  # noqa: E402
    LegalAgentBenchmarkError,
    run_legal_agent_benchmark,
)
from evaluation.multiturn_evaluation import (  # noqa: E402
    MultiTurnEvaluationError,
    run_multiturn_evaluation,
)
from app.rag.embeddings import get_embedding_model  # noqa: E402
from legal_knowledge.retriever import LegalRetriever  # noqa: E402
from legal_knowledge.vector_store import (  # noqa: E402
    LegalVectorStore,
)
from evaluation.skill_evaluator import run_skill_benchmark  # noqa: E402
from evaluation.skill_models import SkillEvaluationError  # noqa: E402
from evaluation.runner import (  # noqa: E402
    AgentEvaluationError,
    BackendAgentClient,
    MissingEvaluationAuthenticationToken,
    RealEvaluationRunner,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Run the three allowlisted N2.2 Cases through the existing "
            "Spring Boot Agent proxy."
        )
    )
    parser.add_argument(
        "case_directory",
        nargs="?",
        type=Path,
        default=None,
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output path; defaults to latest.json or latest_benchmark.json.",
    )
    parser.add_argument(
        "--report-mode",
        choices=(
            "score",
            "benchmark",
            "skill",
            "legal",
            "legal-retrieval",
            "legal-agent",
            "multi-turn",
        ),
        default="score",
        help="score and benchmark use Agent evaluation; skill is offline and deterministic.",
    )
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--timeout", type=float, default=180.0)
    parser.add_argument("--legal-predictions", type=Path, default=None)
    parser.add_argument("--legal-agent-observations", type=Path, default=None)
    parser.add_argument("--multiturn-baseline", type=Path, default=None)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        if args.report_mode == "multi-turn":
            dataset_path = args.case_directory or (
                REPOSITORY_ROOT
                / "evaluation"
                / "datasets"
                / "legal_agent"
                / "multi_turn_cases.json"
            )
            baseline_path = args.multiturn_baseline or (
                REPOSITORY_ROOT
                / "evaluation"
                / "datasets"
                / "legal_agent"
                / "multi_turn_baseline.json"
            )
            output_path = args.output or (
                REPOSITORY_ROOT
                / "evaluation"
                / "reports"
                / "latest_multiturn_eval.json"
            )
            report = run_multiturn_evaluation(
                dataset_path, baseline_path, output_path
            )
        elif args.report_mode == "legal-agent":
            dataset_path = args.case_directory or (
                REPOSITORY_ROOT
                / "evaluation"
                / "datasets"
                / "legal_agent"
                / "legal_agent_cases_v2.json"
            )
            observations_path = args.legal_agent_observations or (
                REPOSITORY_ROOT
                / "evaluation"
                / "datasets"
                / "legal_agent"
                / "legal_agent_baseline_v2.json"
            )
            output_path = args.output or (
                REPOSITORY_ROOT
                / "evaluation"
                / "reports"
                / "latest_legal_agent_benchmark.json"
            )
            report = run_legal_agent_benchmark(
                dataset_path,
                observations_path,
                AI_SERVICE_ROOT
                / "legal_knowledge"
                / "datasets"
                / "laws"
                / "verified",
                output_path,
            )
        elif args.report_mode == "legal-retrieval":
            dataset_path = args.case_directory or (
                REPOSITORY_ROOT
                / "evaluation"
                / "datasets"
                / "legal_agent"
                / "legal_retrieval_cases.json"
            )
            output_path = args.output or (
                REPOSITORY_ROOT
                / "evaluation"
                / "reports"
                / "latest_legal_retrieval.json"
            )
            retriever = LegalRetriever(
                LegalVectorStore(
                    AI_SERVICE_ROOT / "data" / "legal_chroma",
                    embeddings=get_embedding_model(),
                )
            )
            report = run_legal_retrieval_evaluation(
                retriever, dataset_path, output_path
            )
        elif args.report_mode == "legal":
            dataset_path = args.case_directory or (
                REPOSITORY_ROOT / "evaluation" / "datasets" / "legal_agent" / "gold_cases.json"
            )
            if dataset_path.is_dir():
                dataset_path = dataset_path / "gold_cases.json"
            predictions_path = args.legal_predictions or (
                REPOSITORY_ROOT / "evaluation" / "datasets" / "legal_agent" / "baseline_predictions.json"
            )
            output_path = args.output or (
                REPOSITORY_ROOT / "evaluation" / "reports" / "latest_legal_eval.json"
            )
            report = LegalEvaluationRunner(BaselineFileAgentAdapter(predictions_path)).run(dataset_path, output_path)
        elif args.report_mode == "skill":
            case_directory = args.case_directory or (
                REPOSITORY_ROOT / "evaluation" / "datasets" / "skills"
            )
            output_path = args.output or (
                REPOSITORY_ROOT / "evaluation" / "reports" / "latest_skill.json"
            )
            report = run_skill_benchmark(case_directory, output_path)
        else:
            case_directory = args.case_directory or (
                REPOSITORY_ROOT / "evaluation" / "datasets" / "cases"
            )
            client = BackendAgentClient.from_environment(
                base_url=args.base_url,
                timeout_seconds=args.timeout,
            )
            default_name = (
                "latest_benchmark.json"
                if args.report_mode == "benchmark"
                else "latest.json"
            )
            output_path = args.output or (
                REPOSITORY_ROOT / "evaluation" / "reports" / default_name
            )
            runner = RealEvaluationRunner(client)
            report = (
                runner.run_benchmark(case_directory, output_path)
                if args.report_mode == "benchmark"
                else runner.run(case_directory, output_path)
            )
    except MissingEvaluationAuthenticationToken as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except (
        AgentEvaluationError,
        LegalAgentBenchmarkError,
        LegalEvaluationError,
        LegalRetrievalEvaluationError,
        N2CaseValidationError,
        SkillEvaluationError,
        MultiTurnEvaluationError,
    ) as exc:
        print(f"Evaluation failed safely: {exc}", file=sys.stderr)
        return 1

    if args.report_mode == "multi-turn":
        print("Multi-turn Legal Agent Evaluation")
        print(f"Cases: {report.cases}")
        print(f"Metrics: {json.dumps(report.metrics, ensure_ascii=False)}")
        print(f"HITL Preparation: {json.dumps(report.hitl_preparation, ensure_ascii=False)}")
        print(f"Report: {output_path}")
    elif args.report_mode == "legal-agent":
        print("Legal Agent Benchmark")
        print(f"Cases: {report.cases}")
        for group in ("retrieval", "citation", "reasoning", "consistency"):
            label = group.title()
            print(f"{label}: {json.dumps(report.metrics[group], ensure_ascii=False)}")
        print(f"Report: {output_path}")
    elif args.report_mode == "legal-retrieval":
        print("Legal Retrieval Evaluation")
        print(f"Cases: {report.cases}")
        print("Metrics: " + json.dumps(report.metrics, ensure_ascii=False))
        print(f"Report: {output_path}")
    elif args.report_mode == "legal":
        print("Legal Evaluation Complete")
        print(f"Cases: {report.cases}")
        print(f"Metrics: {json.dumps(report.metrics, ensure_ascii=False)}")
        print(f"Report: {output_path}")
    else:
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
