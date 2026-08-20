"""Phase N1 black-box evaluation framework."""

from .models import EvaluationCase, ExpectedResult
from .reporting import EvaluationReport, build_report, write_report
from .runner import EvaluationRunner
from .scoring import CaseScores, score_case

__all__ = [
    "CaseScores",
    "EvaluationCase",
    "EvaluationReport",
    "EvaluationRunner",
    "ExpectedResult",
    "build_report",
    "score_case",
    "write_report",
]
