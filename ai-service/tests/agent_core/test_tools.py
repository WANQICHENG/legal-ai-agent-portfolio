from __future__ import annotations

import unittest
from typing import Any

from pydantic import BaseModel, ConfigDict, ValidationError

from app.agent_core.errors import (
    AgentToolBudgetExceededError,
    AgentToolError,
    AgentToolNotAllowedError,
    AgentToolNotFoundError,
)
from app.agent_core.profiles import COMMERCIAL_LEGAL_REVIEW_PROFILE
from app.agent_core.schemas import AgentRuntimeContext, ToolExecutionResult
from app.agent_core.tools.base import AgentTool
from app.agent_core.tools.contract_evidence_search import (
    ContractEvidenceSearchInput,
    ContractEvidenceSearchTool,
)
from app.agent_core.tools.contract_metadata import (
    ContractMetadata,
    ContractMetadataInput,
    ContractMetadataTool,
)
from app.agent_core.tools.registry import ToolRegistry
from app.schemas.evidence import ContractEvidence


def runtime(*, max_tool_calls: int = 8) -> AgentRuntimeContext:
    return AgentRuntimeContext(
        run_id="run-tools",
        user_id=1,
        document_id="doc-A",
        skill="commercial-legal.review",
        max_tool_calls=max_tool_calls,
    )


class FakeRetriever:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def search_evidence(self, **kwargs: Any) -> list[ContractEvidence]:
        self.calls.append(kwargs)
        return [
            ContractEvidence(
                document_id=kwargs["document_id"],
                filename="contract-A.pdf",
                page=2,
                chunk_index=4,
                quote="付款期限为九十日。",
            )
        ]


class FakeMetadataProvider:
    def __init__(self, found: bool = True) -> None:
        self.found = found
        self.calls: list[dict[str, str]] = []

    def get_metadata(self, *, user_id: str, document_id: str) -> ContractMetadata | None:
        self.calls.append({"user_id": user_id, "document_id": document_id})
        if not self.found:
            return None
        return ContractMetadata(
            document_id=document_id,
            filename="contract-A.pdf",
            file_type="pdf",
            chunk_count=5,
            available_pages=[1, 2],
        )


class NoArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")


class FakeTool(AgentTool[NoArguments]):
    name = "contract_metadata"
    arguments_model = NoArguments

    def __init__(self) -> None:
        self.runtime: AgentRuntimeContext | None = None

    async def execute(
        self,
        *,
        runtime: AgentRuntimeContext,
        arguments: NoArguments,
    ) -> ToolExecutionResult:
        self.runtime = runtime
        return ToolExecutionResult(
            tool_name=self.name,
            success=True,
            data={},
            result_count=0,
        )


class ContractEvidenceSearchToolTest(unittest.IsolatedAsyncioTestCase):
    def test_input_has_no_scope_fields_and_rejects_injection(self) -> None:
        self.assertNotIn("user_id", ContractEvidenceSearchInput.model_fields)
        self.assertNotIn("document_id", ContractEvidenceSearchInput.model_fields)

        for injected in ({"user_id": 999}, {"document_id": "doc-B"}):
            with self.subTest(injected=injected), self.assertRaises(ValidationError):
                ContractEvidenceSearchInput.model_validate(
                    {"query": "付款", "top_k": 2, **injected}
                )

    async def test_retriever_scope_only_comes_from_runtime(self) -> None:
        retriever = FakeRetriever()
        tool = ContractEvidenceSearchTool(retriever)  # type: ignore[arg-type]

        result = await tool.execute(
            runtime=runtime(),
            arguments=ContractEvidenceSearchInput(query=" 付款期限 ", top_k=3),
        )

        self.assertEqual(
            retriever.calls,
            [
                {
                    "query": "付款期限",
                    "user_id": "1",
                    "limit": 3,
                    "document_id": "doc-A",
                }
            ],
        )
        self.assertEqual(result.result_count, 1)
        self.assertEqual(result.data["evidence"][0]["document_id"], "doc-A")
        self.assertEqual(result.data["evidence"][0]["quote"], "付款期限为九十日。")


class ContractMetadataToolTest(unittest.IsolatedAsyncioTestCase):
    def test_input_rejects_scope_fields(self) -> None:
        self.assertNotIn("user_id", ContractMetadataInput.model_fields)
        self.assertNotIn("document_id", ContractMetadataInput.model_fields)
        with self.assertRaises(ValidationError):
            ContractMetadataInput.model_validate({"document_id": "doc-B"})

    async def test_provider_scope_only_comes_from_runtime(self) -> None:
        provider = FakeMetadataProvider()
        result = await ContractMetadataTool(provider).execute(
            runtime=runtime(),
            arguments=ContractMetadataInput(),
        )

        self.assertEqual(provider.calls, [{"user_id": "1", "document_id": "doc-A"}])
        self.assertEqual(result.result_count, 1)
        self.assertEqual(result.data["metadata"]["document_id"], "doc-A")
        self.assertEqual(result.data["metadata"]["available_pages"], [1, 2])

    async def test_missing_metadata_returns_empty_result_without_scope_fallback(self) -> None:
        provider = FakeMetadataProvider(found=False)
        result = await ContractMetadataTool(provider).execute(
            runtime=runtime(),
            arguments=ContractMetadataInput(),
        )

        self.assertEqual(result.result_count, 0)
        self.assertIsNone(result.data["metadata"])
        self.assertEqual(provider.calls[0]["document_id"], "doc-A")


class ToolRegistryTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.registry = ToolRegistry()
        self.tool = FakeTool()
        self.registry.register(self.tool)

    async def test_unknown_tool_is_rejected(self) -> None:
        with self.assertRaises(AgentToolNotFoundError):
            await self.registry.execute(
                name="unknown",
                runtime=runtime(),
                profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
                arguments={},
                tool_calls_used=0,
            )

    async def test_disallowed_tool_is_rejected(self) -> None:
        restricted = COMMERCIAL_LEGAL_REVIEW_PROFILE.model_copy(
            update={"allowed_tools": frozenset({"contract_evidence_search"})}
        )
        with self.assertRaises(AgentToolNotAllowedError):
            await self.registry.execute(
                name="contract_metadata",
                runtime=runtime(),
                profile=restricted,
                arguments={},
                tool_calls_used=0,
            )

    async def test_allowed_tool_executes_with_original_runtime(self) -> None:
        context = runtime()
        result = await self.registry.execute(
            name="contract_metadata",
            runtime=context,
            profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
            arguments={},
            tool_calls_used=0,
        )

        self.assertTrue(result.success)
        self.assertIs(self.tool.runtime, context)

    async def test_budget_exhaustion_is_rejected_before_execution(self) -> None:
        with self.assertRaises(AgentToolBudgetExceededError):
            await self.registry.execute(
                name="contract_metadata",
                runtime=runtime(max_tool_calls=1),
                profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
                arguments={},
                tool_calls_used=1,
            )
        self.assertIsNone(self.tool.runtime)

    async def test_registry_rejects_scope_in_tool_arguments(self) -> None:
        with self.assertRaises(AgentToolError):
            await self.registry.execute(
                name="contract_metadata",
                runtime=runtime(),
                profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
                arguments={"user_id": 999, "document_id": "doc-B"},
                tool_calls_used=0,
            )
        self.assertIsNone(self.tool.runtime)


if __name__ == "__main__":
    unittest.main()
