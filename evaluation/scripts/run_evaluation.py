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
        choices=("score", "benchmark", "skill"),
        default="score",
        help="score and benchmark use Agent evaluation; skill is offline and deterministic.",
    )
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--timeout", type=float, default=180.0)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        if args.report_mode == "skill":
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
    except (AgentEvaluationError, N2CaseValidationError, SkillEvaluationError) as exc:
        print(f"Evaluation failed safely: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
