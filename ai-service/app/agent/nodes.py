"""Observable node implementations for the legal RAG agent graph."""

from __future__ import annotations

from langchain_core.documents import Document
from langchain_core.tools import BaseTool

from app.agent.state import AgentState
from app.rag.chat_chain import build_rag_prompt
from app.services.llm_service import LLMService
from app.skill.bootstrap import CONTRACT_REVIEW_SKILL_NAME, ensure_contract_review_skill
from app.skill.executor import SkillExecutor

CONTRACT_TERMS = ("合同", "协议", "contract", "agreement")
REVIEW_TERMS = ("审查", "审阅", "审核", "风险", "分析这份", "review")


class AgentNodes:
    def __init__(self, rag_tool: BaseTool, llm_service: LLMService, skill_executor: SkillExecutor) -> None:
        self._rag_tool = rag_tool
        self._llm_service = llm_service
        self._skill_executor = skill_executor

    async def decide(self, state: AgentState) -> dict:
        return {"reasoning_stage": "deciding", "stages": ["deciding"], "selected_route": "rag_search", "selected_tool": None, "skill_name": state.get("skill_name", ""), "error": None}

    async def skill_router(self, state: AgentState) -> dict:
        question = state["question"].lower()
        if any(term in question for term in CONTRACT_TERMS) and any(term in question for term in REVIEW_TERMS):
            return {"selected_route": "contract_review", "skill_name": CONTRACT_REVIEW_SKILL_NAME}
        return {"skill_name": ""}

    async def execute_skill(self, state: AgentState) -> dict:
        result = await self._skill_executor.execute(
            definition=ensure_contract_review_skill(),
            question=state["question"],
            context={"user_id": state["user_id"], "top_k": state.get("top_k", 5)},
        )
        return {
            "reasoning_stage": "generating",
            "stages": ["retrieving", "generating"],
            "selected_tool": "retriever",
            "retrieved_documents": result.retrieved_documents,
            "skill_name": result.skill,
            "answer": result.analysis.model_dump_json(),
        }

    async def retrieve(self, state: AgentState) -> dict:
        documents = await self._rag_tool.ainvoke(
            {"query": state["question"], "user_id": state["user_id"], "top_k": state.get("top_k", 5)}
        )
        return {"reasoning_stage": "retrieving", "stages": ["retrieving"], "selected_tool": "retriever", "retrieved_documents": documents}

    async def generate(self, state: AgentState) -> dict:
        documents = [Document(page_content=item["content"], metadata=item.get("metadata", {})) for item in state.get("retrieved_documents", [])]
        answer = await self._llm_service.chat(build_rag_prompt(state["question"], documents))
        return {"reasoning_stage": "generating", "stages": ["generating"], "answer": answer}


def route_after_skill_router(state: AgentState) -> str:
    return state["selected_route"]
