"""Minimal trusted-scope contract metadata tool and provider boundary."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from app.agent_core.schemas import AgentRuntimeContext, ToolExecutionResult
from app.agent_core.tools.base import AgentTool
from app.rag.vector_store import ChromaVectorStore


class ContractMetadataInput(BaseModel):
    """No LLM-controlled scope fields are accepted."""

    model_config = ConfigDict(extra="forbid")


class ContractMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    document_id: str
    filename: str
    file_type: str | None = None
    chunk_count: int = Field(ge=0)
    available_pages: list[int] = Field(default_factory=list)


class MetadataProvider(Protocol):
    def get_metadata(
        self,
        *,
        user_id: str,
        document_id: str,
    ) -> ContractMetadata | None: ...


class VectorStoreMetadataProvider:
    """Adapter over the existing user-scoped Chroma document listing."""

    def __init__(self, vector_store: ChromaVectorStore) -> None:
        self._vector_store = vector_store

    def get_metadata(
        self,
        *,
        user_id: str,
        document_id: str,
    ) -> ContractMetadata | None:
        for document in self._vector_store.list_documents(user_id):
            if document.document_id == document_id:
                suffix = Path(document.filename).suffix.lower().lstrip(".") or None
                return ContractMetadata(
                    document_id=document.document_id,
                    filename=document.filename,
                    file_type=suffix,
                    chunk_count=document.chunk_count,
                    available_pages=[],
                )
        return None


class ContractMetadataTool(AgentTool[ContractMetadataInput]):
    name = "contract_metadata"
    arguments_model = ContractMetadataInput

    def __init__(self, provider: MetadataProvider) -> None:
        self._provider = provider

    async def execute(
        self,
        *,
        runtime: AgentRuntimeContext,
        arguments: ContractMetadataInput,
    ) -> ToolExecutionResult:
        del arguments
        metadata = await run_in_threadpool(
            self._provider.get_metadata,
            user_id=str(runtime.user_id),
            document_id=runtime.document_id,
        )
        return ToolExecutionResult(
            tool_name=self.name,
            success=True,
            data={"metadata": metadata.model_dump() if metadata else None},
            result_count=1 if metadata else 0,
        )
