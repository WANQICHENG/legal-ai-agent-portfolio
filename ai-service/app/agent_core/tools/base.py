"""Uniform separation between trusted runtime scope and LLM arguments."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Generic, Mapping, TypeVar

from pydantic import BaseModel

from app.agent_core.schemas import AgentRuntimeContext, ToolExecutionResult

ArgumentsT = TypeVar("ArgumentsT", bound=BaseModel)


class AgentTool(ABC, Generic[ArgumentsT]):
    name: str
    arguments_model: type[ArgumentsT]

    def validate_arguments(self, arguments: Mapping[str, Any]) -> ArgumentsT:
        return self.arguments_model.model_validate(dict(arguments))

    @abstractmethod
    async def execute(
        self,
        *,
        runtime: AgentRuntimeContext,
        arguments: ArgumentsT,
    ) -> ToolExecutionResult:
        """Execute with system-owned scope and separately validated arguments."""
