"""Tool lookup, capability enforcement, validation, and budget checks."""

from __future__ import annotations

from typing import Any, Mapping

from pydantic import ValidationError

from app.agent_core.errors import (
    AgentToolBudgetExceededError,
    AgentToolError,
    AgentToolNotAllowedError,
    AgentToolNotFoundError,
)
from app.agent_core.schemas import AgentRuntimeContext, AgentSkillProfile, ToolExecutionResult
from app.agent_core.tools.base import AgentTool


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, AgentTool] = {}

    def register(self, tool: AgentTool) -> None:
        if not tool.name:
            raise ValueError("tool name must not be blank")
        if tool.name in self._tools:
            raise ValueError(f"tool is already registered: {tool.name}")
        self._tools[tool.name] = tool

    def get(self, name: str) -> AgentTool:
        try:
            return self._tools[name]
        except KeyError as exc:
            raise AgentToolNotFoundError(f"unknown Agent Core tool: {name}") from exc

    async def execute(
        self,
        *,
        name: str,
        runtime: AgentRuntimeContext,
        profile: AgentSkillProfile,
        arguments: Mapping[str, Any],
        tool_calls_used: int,
    ) -> ToolExecutionResult:
        if tool_calls_used < 0:
            raise ValueError("tool_calls_used must not be negative")
        if tool_calls_used >= runtime.max_tool_calls:
            raise AgentToolBudgetExceededError("Agent Core tool-call budget exhausted")

        tool = self.get(name)
        if name not in profile.allowed_tools:
            raise AgentToolNotAllowedError(
                f"tool {name!r} is not allowed for skill {profile.name!r}"
            )
        try:
            validated = tool.validate_arguments(arguments)
        except ValidationError as exc:
            raise AgentToolError(f"invalid arguments for tool {name!r}") from exc
        return await tool.execute(runtime=runtime, arguments=validated)
