import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock

from langchain_core.documents import Document

from app.agent.graph import build_agent_graph, create_initial_agent_state
from app.rag.retriever import DocumentRetriever
from app.services.llm_service import LLMService
from app.skill import (
    ContractReviewSkill,
    SkillDefinition,
    get_skill,
    get_skill_definition,
    load_skill_definition,
    register_skill,
)


class MarkdownSkillLoaderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.definition_path = (
            Path(__file__).parents[1]
            / "app"
            / "skill_definitions"
            / "contract_review.md"
        )
        definition = load_skill_definition(cls.definition_path)
        if get_skill_definition(definition.name) is None:
            register_skill(definition)

    def test_markdown_skill_and_metadata_are_loaded(self) -> None:
        definition = load_skill_definition(self.definition_path)

        self.assertIsInstance(definition, SkillDefinition)
        self.assertEqual(definition.name, "contract_review")
        self.assertEqual(definition.description, "合同风险审查")
        self.assertIn("# Workflow", definition.content)
        self.assertIn("这里保存 Skill 描述。", definition.content)
        self.assertNotIn("---", definition.content)

    def test_definition_can_be_registered_without_replacing_runtime_skill(self) -> None:
        definition = get_skill_definition("contract_review")
        executable_skill = get_skill("contract_review")

        self.assertIsInstance(definition, SkillDefinition)
        self.assertIsInstance(executable_skill, ContractReviewSkill)
        self.assertEqual(definition.description, "合同风险审查")
        self.assertEqual(executable_skill.description, "合同风险审查技能")

    def test_loader_reads_a_skill_from_an_arbitrary_directory(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "legal_qa.md"
            path.write_text(
                "---\n"
                "name: legal_qa\n"
                "description: 法律问答配置\n"
                "version: 1.0\n"
                "---\n\n"
                "# Workflow\n\n"
                "占位内容。\n",
                encoding="utf-8",
            )

            definition = load_skill_definition(path)

        self.assertEqual(definition.name, "legal_qa")
        self.assertEqual(definition.description, "法律问答配置")
        self.assertEqual(definition.content, "# Workflow\n\n占位内容。")


class ExternalSkillAgentCompatibilityTest(unittest.IsolatedAsyncioTestCase):
    async def test_registered_definition_does_not_change_agent_execution(self) -> None:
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

        self.assertEqual(state["skill_name"], "")
        self.assertEqual(state["selected_route"], "rag_search")
        self.assertEqual(state["selected_tool"], "retriever")
        self.assertEqual(state["answer"], "合同包含违约责任约定。[资料1]")


if __name__ == "__main__":
    unittest.main()

