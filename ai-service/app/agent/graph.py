"""LangGraph construction for the observable legal Agent."""

from langchain_core.runnables import Runnable
from langgraph.graph import END, START, StateGraph

from app.agent.nodes import AgentNodes, route_after_skill_router
from app.agent.state import AgentState
from app.agent.tools import create_rag_retriever_tool
from app.rag.retriever import DocumentRetriever
from app.services.llm_service import LLMService
from app.skill.executor import SkillExecutor


def build_agent_graph(retriever: DocumentRetriever, llm_service: LLMService) -> Runnable:
    nodes = AgentNodes(
        rag_tool=create_rag_retriever_tool(retriever),
        llm_service=llm_service,
        skill_executor=SkillExecutor(retriever, llm_service),
    )
    builder = StateGraph(AgentState)
    builder.add_node("decide", nodes.decide)
    builder.add_node("skill_router", nodes.skill_router)
    builder.add_node("skill_executor", nodes.execute_skill)
    builder.add_node("rag_tool", nodes.retrieve)
    builder.add_node("generate", nodes.generate)
    builder.add_edge(START, "decide")
    builder.add_edge("decide", "skill_router")
    builder.add_conditional_edges(
        "skill_router",
        route_after_skill_router,
        {"contract_review": "skill_executor", "rag_search": "rag_tool", "direct_answer": "generate"},
    )
    builder.add_edge("skill_executor", END)
    builder.add_edge("rag_tool", "generate")
    builder.add_edge("generate", END)
    return builder.compile()


def create_initial_agent_state(question: str, user_id: str, top_k: int) -> AgentState:
    return {
        "question": question,
        "user_id": user_id,
        "top_k": top_k,
        "selected_tool": None,
        "retrieved_documents": [],
        "stages": [],
        "skill_name": "",
        "error": None,
    }
