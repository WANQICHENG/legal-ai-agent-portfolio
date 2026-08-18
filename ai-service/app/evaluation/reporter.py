"""Human-readable terminal and complete JSON output for evaluation runs."""

from __future__ import annotations

from pathlib import Path

from app.evaluation.schemas import EvalRunResult


def render_terminal_summary(result: EvalRunResult) -> str:
    micro = result.micro
    lines = [
        "Agent Evaluation v1",
        "",
        f"Engine: {result.engine_label}",
        f"Cases: {micro.case_count}",
        "",
        f"Gold risks:                 {micro.gold_risk_count}",
        f"Detected risks:             {micro.actual_risk_count}",
        f"Matched risks:              {micro.matched_risk_count}",
        "",
        f"Risk Recall:                {_percentage(micro.risk_recall)}",
        f"Gold Citation Accuracy:     {_percentage(micro.gold_citation_accuracy)}",
        f"Gold Citation Precision:    {_percentage(micro.gold_citation_precision)}",
        f"Citation Integrity:         {_percentage(micro.citation_integrity_precision)}",
        f"Gold-based Unsupported Rate:{_percentage(micro.unsupported_claim_rate):>8}",
        "",
        "Gold Citation metrics measure alignment to human Gold Evidence and are ",
        "affected by Gold coverage; Citation Integrity is Gold-independent.",
        "",
        f"Known Hallucinations: {micro.known_hallucination_count}",
        f"Avg latency:          {_milliseconds(result.average_latency_ms)}",
        f"Retry rate:           {_percentage(result.retry_rate)}",
        f"Avg tool calls:       {_number(result.average_tool_calls)}",
        f"Max tool calls:       {_number(result.max_tool_calls)}",
        f"Code revision:        {result.code_revision}",
    ]
    return "\n".join(lines)


def write_json_report(result: EvalRunResult, path: str | Path) -> None:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(result.model_dump_json(indent=2), encoding="utf-8")


def _percentage(value: float | None) -> str:
    return "N/A" if value is None else f"{value:.2%}"


def _milliseconds(value: float | None) -> str:
    return "N/A" if value is None else f"{value / 1000:.2f}s"


def _number(value: float | int | None) -> str:
    return "N/A" if value is None else f"{value:.2f}"
