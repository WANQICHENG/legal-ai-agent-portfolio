from __future__ import annotations

import asyncio
import json
from dataclasses import FrozenInstanceError
from datetime import datetime, timezone
from typing import Any

import pytest

from app.agent_core.runner import AgentCoreRunner
from app.agent_core.schemas import VerifiedAgentResult
from app.agent_core.trace_context import TraceContext
from legal_skills.resolver import (
    SkillResolutionCode,
    SkillResolutionError,
    SkillResolver,
)
from legal_skills.runtime_adapter import (
    SkillRuntimeAdapter,
    SkillRuntimeAdapterError,
)
from legal_skills.runtime_context import AgentExecutionContext
from legal_skills.scene_loader import load_skill_definitions
from legal_skills.scene_registry import SkillRegistry


_FIXED_TIME = datetime(2026, 8, 26, 10, 0, tzinfo=timezone.utc)


class CapturingGraph:
    def __init__(self) -> None:
        self.states: list[dict[str, Any]] = []

    async def ainvoke(self, input: dict[str, Any]) -> dict[str, Any]:
        self.states.append(input)
        return {
            **input,
            "final_result": VerifiedAgentResult(
                summary="No evidence-verified contract risks.",
                issues=[],
            ),
        }


def _resolver() -> SkillResolver:
    registry = SkillRegistry()
    for definition in load_skill_definitions():
        registry.register(definition)
    return SkillResolver(registry, now_factory=lambda: _FIXED_TIME)


def _skill_context():
    return _resolver().resolve("saas_contract_review", "v1.0")


def _execution_context() -> AgentExecutionContext:
    return SkillRuntimeAdapter(
        request_id_factory=lambda: "skill-run-001",
        now_factory=lambda: _FIXED_TIME,
        workflow_version="v1",
    ).adapt(_skill_context())


def test_skill_context_adapts_to_safe_runtime_context() -> None:
    context = _execution_context()

    assert context.request_id == "skill-run-001"
    assert context.skill_context_id.startswith("sc_")
    assert context.skill_id == "saas_contract_review"
    assert context.skill_version == "v1.0"
    assert context.workflow_template == "contract_review_v1"
    assert context.workflow_version == "v1"
    assert context.created_at == _FIXED_TIME


def test_runtime_metadata_is_frozen_snapshot() -> None:
    source = _skill_context()
    runtime_context = SkillRuntimeAdapter(
        request_id_factory=lambda: "skill-run-frozen",
        now_factory=lambda: _FIXED_TIME,
    ).adapt(source)

    with pytest.raises(FrozenInstanceError):
        source.skill_id = "changed"  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        runtime_context.skill_id = "changed"  # type: ignore[misc]

    assert runtime_context.skill_id == "saas_contract_review"
    assert runtime_context.skill_version == "v1.0"


def test_unknown_skill_and_invalid_context_fail_closed() -> None:
    with pytest.raises(SkillResolutionError) as captured:
        _resolver().resolve("unknown_skill", "v1.0")
    assert captured.value.code is SkillResolutionCode.SKILL_NOT_FOUND

    with pytest.raises(
        SkillRuntimeAdapterError,
        match="INVALID_SKILL_CONTEXT",
    ):
        SkillRuntimeAdapter().adapt(object())  # type: ignore[arg-type]


def test_runner_without_skill_context_keeps_legacy_path() -> None:
    graph = CapturingGraph()
    runner = AgentCoreRunner(
        graph,
        run_id_factory=lambda: "legacy-run-id",
    )

    result = asyncio.run(
        runner.run(
            user_id=1,
            document_id="doc-legacy",
            question="review contract",
        )
    )

    runtime = graph.states[0]["runtime"]
    assert runtime.run_id == "legacy-run-id"
    assert "execution_context" not in graph.states[0]
    assert "skill_context_id" not in graph.states[0]
    assert result.issues == []


def test_runner_binds_safe_metadata_without_changing_graph_input(
    caplog: pytest.LogCaptureFixture,
) -> None:
    graph = CapturingGraph()
    runner = AgentCoreRunner(
        graph,
        run_id_factory=lambda: "unused-legacy-id",
    )
    context = _execution_context()

    with caplog.at_level("INFO", logger="app.agent_core.runner"):
        result = asyncio.run(
            runner.run(
                user_id=1,
                document_id="doc-skill",
                question="sensitive-user-question",
                execution_context=context,
            )
        )

    runtime = graph.states[0]["runtime"]
    assert runtime.run_id == context.request_id
    assert "execution_context" not in graph.states[0]
    assert "skill_context_id" not in graph.states[0]
    assert result.issues == []

    messages = "\n".join(caplog.messages)
    assert context.skill_context_id in messages
    assert context.skill_id in messages
    assert context.skill_version in messages
    for forbidden in (
        "sensitive-user-question",
        "contract-content",
        "evidence-content",
        "prompt-content",
        "secret-value",
    ):
        assert forbidden not in messages


def test_context_and_trace_metadata_exclude_sensitive_fields() -> None:
    context = _execution_context()
    trace = TraceContext(
        trace_id="trace-1",
        run_id=context.request_id,
        node_name="runner",
        status="success",
        skill_context_id=context.skill_context_id,
        skill_id=context.skill_id,
        skill_version=context.skill_version,
    )

    assert trace.skill_context_id == context.skill_context_id
    payload = context.to_dict()
    serialized = json.dumps(payload).lower()
    for forbidden in (
        "contract_content",
        "document_text",
        "evidence",
        "prompt",
        "llm_output",
        "jwt",
        "api_key",
        "user_secret",
    ):
        assert forbidden not in payload
        assert forbidden not in serialized
