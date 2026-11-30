"""Document-scoped evidence retrieval tool."""

from pydantic import BaseModel, ConfigDict, Field, field_validator
from starlette.concurrency import run_in_threadpool

from app.agent_core.schemas import AgentRuntimeContext, ToolExecutionResult
from app.agent_core.tools.base import AgentTool
from app.rag.retriever import DocumentRetriever


class ContractEvidenceSearchInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str
    top_k: int = Field(default=5, ge=1, le=5)

    @field_validator("query")
    @classmethod
    def query_must_not_be_blank(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("query must not be blank")
        return normalized


class ContractEvidenceSearchTool(AgentTool[ContractEvidenceSearchInput]):
    name = "contract_evidence_search"
    arguments_model = ContractEvidenceSearchInput

    def __init__(self, retriever: DocumentRetriever) -> None:
        self._retriever = retriever

    async def execute(
        self,
        *,
        runtime: AgentRuntimeContext,
        arguments: ContractEvidenceSearchInput,
    ) -> ToolExecutionResult:
        evidence = await run_in_threadpool(
            self._retriever.search_evidence,
            query=arguments.query,
            user_id=str(runtime.user_id),
            limit=arguments.top_k,
            document_id=runtime.document_id,
        )
        return ToolExecutionResult(
            tool_name=self.name,
            success=True,
            data={"evidence": [item.model_dump() for item in evidence]},
            result_count=len(evidence),
        )
