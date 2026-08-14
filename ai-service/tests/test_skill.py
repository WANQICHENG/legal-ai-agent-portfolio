import unittest
from typing import Any
from unittest.mock import AsyncMock, Mock

from langchain_core.documents import Document

from app.agent.graph import build_agent_graph, create_initial_agent_state
from app.rag.retriever import DocumentRetriever
from app.services.llm_service import LLMService
from app.skill import ContractReviewSkill, LegalSkill, get_skill, register_skill


class ExampleSkill(LegalSkill):
    name = "test_example_skill"
    description = "Test-only skill"

    def execute(self, **kwargs: Any) -> dict[str, str]:
        return {"skill": self.name, "status": "ok"}


class SkillRegistryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if get_skill(ExampleSkill.name) is None:
            register_skill(ExampleSkill())

    def test_skill_can_be_registered_and_retrieved(self) -> None:
        skill = get_skill("test_example_skill")

        self.assertIsNotNone(skill)
        self.assertIsInstance(skill, LegalSkill)
        self.assertEqual(skill.name, "test_example_skill")

    def test_contract_review_skill_is_registered(self) -> None:
        skill = get_skill("contract_review")

        self.assertIsInstance(skill, ContractReviewSkill)
        self.assertEqual(skill.description, "合同风险审查技能")
        self.assertEqual(
            skill.execute(),
            {"skill": "contract_review", "status": "not implemented"},
        )


class SkillRouterAgentCompatibilityTest(unittest.IsolatedAsyncioTestCase):
    async def test_agent_runs_through_reserved_skill_router(self) -> None:
        retriever = Mock(spec=DocumentRetriever)
        retriever.search.return_value = [
            Document(
                page_content="合同约定了违约责任。",
                metadata={"source": "contract.txt"},
            )
        ]
        llm_service = AsyncMock(spec=LLMService)
        llm_service.chat.return_value = "合同包含违约责任约定。[资料1]"
        graph = build_agent_graph(retriever, llm_service)

        state = await graph.ainvoke(
            create_initial_agent_state("合同违约责任是什么？", "user-a", 5)
        )

        self.assertIn("skill_router", graph.get_graph().nodes)
        self.assertEqual(state["skill_name"], "")
        self.assertEqual(state["selected_route"], "rag_search")
        self.assertEqual(state["selected_tool"], "retriever")
        self.assertEqual(
            state["stages"],
            ["deciding", "retrieving", "generating"],
        )
        self.assertEqual(state["answer"], "合同包含违约责任约定。[资料1]")


if __name__ == "__main__":
    unittest.main()

