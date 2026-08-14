import unittest
from unittest.mock import AsyncMock, Mock

from fastapi.testclient import TestClient
from langchain_core.documents import Document

from app.agent.graph import build_agent_graph, create_initial_agent_state
from app.api.chat import get_llm_service
from app.api.rag_chat import get_retriever
from app.main import app
from app.rag.retriever import DocumentRetriever
from app.services.llm_service import LLMService


class AgentStateObservabilityTest(unittest.IsolatedAsyncioTestCase):
    async def test_graph_preserves_route_tool_documents_and_stages(self) -> None:
        retriever = Mock(spec=DocumentRetriever)
        retriever.search.return_value = [
            Document(
                page_content="合同约定逾期履行应支付违约金。",
                metadata={
                    "document_id": "doc-1",
                    "source": "contract.txt",
                    "chunk_index": 4,
                },
            )
        ]
        llm_service = AsyncMock(spec=LLMService)
        llm_service.chat.return_value = "逾期履行需要承担违约责任。[资料1]"
        graph = build_agent_graph(retriever, llm_service)

        state = await graph.ainvoke(
            create_initial_agent_state("合同违约责任是什么？", "user-a", 5)
        )

        self.assertEqual(state["selected_route"], "rag_search")
        self.assertEqual(state["selected_tool"], "retriever")
        self.assertEqual(state["reasoning_stage"], "generating")
        self.assertEqual(
            state["stages"],
            ["deciding", "retrieving", "generating"],
        )
        self.assertEqual(state["skill_name"], "")
        self.assertEqual(
            state["retrieved_documents"],
            [
                {
                    "content": "合同约定逾期履行应支付违约金。",
                    "metadata": {
                        "document_id": "doc-1",
                        "source": "contract.txt",
                        "chunk_index": 4,
                    },
                }
            ],
        )


class AgentDebugApiTest(unittest.TestCase):
    def setUp(self) -> None:
        self.retriever = Mock(spec=DocumentRetriever)
        self.llm_service = AsyncMock(spec=LLMService)
        app.dependency_overrides[get_retriever] = lambda: self.retriever
        app.dependency_overrides[get_llm_service] = lambda: self.llm_service
        self.client = TestClient(app)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def test_debug_api_returns_observable_agent_state(self) -> None:
        self.retriever.search.return_value = [
            Document(
                page_content="违约方应承担继续履行和赔偿损失等责任。",
                metadata={
                    "document_id": "doc-2",
                    "filename": "agreement.txt",
                    "chunk_index": 1,
                },
            )
        ]
        self.llm_service.chat.return_value = "违约方应按合同承担责任。[资料1]"

        response = self.client.post(
            "/agent/debug",
            headers={"X-Service-Token": "development-only-change-me", "X-User-Id": "user-a"},
            json={"question": "合同违约责任是什么？", "top_k": 5},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "question": "合同违约责任是什么？",
                "route": "rag_search",
                "tool": "retriever",
                "skill": "",
                "stages": ["deciding", "retrieving", "generating"],
                "sources": [
                    {
                        "document_id": "doc-2",
                        "filename": "agreement.txt",
                        "chunk_index": 1,
                    }
                ],
                "answer": "违约方应按合同承担责任。[资料1]",
            },
        )
        self.retriever.search.assert_called_once_with(
            query="合同违约责任是什么？",
            user_id="user-a",
            limit=5,
        )
        self.llm_service.chat.assert_awaited_once()
        prompt = self.llm_service.chat.await_args.args[0]
        self.assertIn("违约方应承担继续履行和赔偿损失等责任", prompt)


if __name__ == "__main__":
    unittest.main()

