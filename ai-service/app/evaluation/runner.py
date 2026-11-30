"""Execution adapters that keep Agent/Legacy calls separate from scoring."""

from __future__ import annotations

import subprocess
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Protocol

from app.agent_core.report_adapter import AgentReportAdapter
from app.agent_core.runner import AgentCoreRunner
from app.evaluation.evaluator import AgentEvaluator
from app.evaluation.metrics import aggregate_macro, aggregate_micro, safe_ratio
from app.evaluation.schemas import EngineExecution, EvalCase, EvalRunResult
from app.rag.retriever import DocumentRetriever
from app.services.llm_service import LLMService
from app.skill.executors.contract_review_executor import ContractReviewExecutor
from app.skill.models import SkillDefinition


class EvaluationEngine(Protocol):
    name: str
    label: str

    async def execute(self, case: EvalCase) -> EngineExecution: ...


class AgentCoreEvaluationEngine:
    """Explicit Agent Core v2 engine; production feature-gate state is irrelevant."""

    name = "agent"
    label = "Agent Core v2"

    def __init__(self, runner: AgentCoreRunner, adapter: AgentReportAdapter) -> None:
        self._runner = runner
        self._adapter = adapter

    async def execute(self, case: EvalCase) -> EngineExecution:
        started = perf_counter()
        verified = await self._runner.run(
            user_id=case.user_id,
            document_id=case.document.document_id,
            question=case.question,
            skill=case.skill,
        )
        report = self._adapter.from_verified(
            verified,
            expected_document_id=case.document.document_id,
        )
        return EngineExecution(
            report=report,
            latency_ms=(perf_counter() - started) * 1000,
            # AgentCoreRunner intentionally exposes only its verified result.
            retry_count=None,
            tool_call_count=None,
        )


class LegacyEvaluationEngine:
    name = "legacy"
    label = "Legacy Contract Review"

    def __init__(
        self,
        retriever: DocumentRetriever,
        llm_service: LLMService,
        definitions: dict[str, SkillDefinition],
    ) -> None:
        self._executor = ContractReviewExecutor(
            retriever,
            llm_service,
            agent_core_v2_enabled=False,
        )
        self._definitions = definitions

    async def execute(self, case: EvalCase) -> EngineExecution:
        definition = self._definitions.get(case.skill)
        if definition is None:
            raise LookupError(f"No Skill Definition for eval skill: {case.skill}")
        started = perf_counter()
        result = await self._executor.execute(
            definition,
            case.question,
            {
                "user_id": str(case.user_id),
                "document_id": case.document.document_id,
                "top_k": 5,
            },
        )
        return EngineExecution(
            report=result.analysis,
            latency_ms=(perf_counter() - started) * 1000,
            retry_count=0,
            tool_call_count=1,
        )


class AgentEvalRunner:
    def __init__(
        self,
        engine: EvaluationEngine,
        evaluator: AgentEvaluator | None = None,
        *,
        repository_root: Path | None = None,
    ) -> None:
        self._engine = engine
        self._evaluator = evaluator or AgentEvaluator()
        self._repository_root = repository_root

    async def run(self, cases: Sequence[EvalCase]) -> EvalRunResult:
        started = perf_counter()
        results = []
        for case in cases:
            execution = await self._engine.execute(case)
            results.append(
                self._evaluator.evaluate(
                    case,
                    execution.report,
                    latency_ms=execution.latency_ms,
                    retry_count=execution.retry_count,
                    tool_call_count=execution.tool_call_count,
                )
            )

        retries = [result.retry_count for result in results if result.retry_count is not None]
        tool_calls = [
            result.tool_call_count
            for result in results
            if result.tool_call_count is not None
        ]
        return EvalRunResult(
            engine=self._engine.name,  # type: ignore[arg-type]
            engine_label=self._engine.label,
            cases=results,
            micro=aggregate_micro(results),
            macro=aggregate_macro(results),
            total_duration_ms=(perf_counter() - started) * 1000,
            average_latency_ms=(
                sum(result.latency_ms for result in results) / len(results)
                if results
                else None
            ),
            retry_rate=(
                safe_ratio(sum(retry > 0 for retry in retries), len(retries))
                if retries
                else None
            ),
            average_tool_calls=(sum(tool_calls) / len(tool_calls) if tool_calls else None),
            max_tool_calls=(max(tool_calls) if tool_calls else None),
            timestamp=datetime.now(timezone.utc),
            code_revision=_code_revision(self._repository_root),
        )


def _code_revision(repository_root: Path | None) -> str:
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=repository_root,
            check=True,
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    revision = completed.stdout.strip()
    return revision or "unknown"
