#!/usr/bin/env python3
"""CLI entry point for the Phase N2.2 real Agent evaluation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from evaluation.n2_models import N2CaseValidationError  # noqa: E402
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
        default=REPOSITORY_ROOT / "evaluation" / "datasets" / "cases",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=REPOSITORY_ROOT / "evaluation" / "reports" / "latest.json",
    )
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--timeout", type=float, default=180.0)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        client = BackendAgentClient.from_environment(
            base_url=args.base_url,
            timeout_seconds=args.timeout,
        )
        report = RealEvaluationRunner(client).run(
            args.case_directory,
            args.output,
        )
    except MissingEvaluationAuthenticationToken as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except (AgentEvaluationError, N2CaseValidationError) as exc:
        print(f"Evaluation failed safely: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
