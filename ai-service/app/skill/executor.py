"""Dispatch Skill Definitions to their explicitly bound executors."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from app.rag.retriever import DocumentRetriever
from app.schemas.legal_report import LegalRiskReport
from app.services.llm_service import LLMService
from app.skill.models import SkillDefinition
from app.skill.registry import get_skill_executor


@dataclass(frozen=True, slots=True)
class SkillExecutionResult:
    skill: str
    analysis: LegalRiskReport
    sources: list[dict[str, Any]]
    retrieved_documents: list[dict[str, Any]]


class SkillExecutionHandler(Protocol):
    async def execute(
        self,
        definition: SkillDefinition,
        question: str,
        context: dict[str, Any],
    ) -> SkillExecutionResult: ...


class SkillExecutor:
    def __init__(
        self,
        retriever: DocumentRetriever,
        llm_service: LLMService,
    ) -> None:
        self._retriever = retriever
        self._llm_service = llm_service

    async def execute(
        self,
        definition: SkillDefinition,
        question: str,
        context: dict[str, Any] | None = None,
    ) -> SkillExecutionResult:
        executor_type = get_skill_executor(definition.name)
        if executor_type is None:
            raise LookupError(f"No executor registered for skill: {definition.name}")
        handler = executor_type(
            retriever=self._retriever,
            llm_service=self._llm_service,
        )
        return await handler.execute(
            definition=definition,
            question=question,
            context=context or {},
        )

