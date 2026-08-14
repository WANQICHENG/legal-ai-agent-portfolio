import operator
from typing import Annotated, Literal, TypedDict

ReasoningStage = Literal["deciding", "retrieving", "generating"]
AgentRoute = Literal["rag_search", "direct_answer", "contract_review"]


class RetrievedDocument(TypedDict):
    content: str
    metadata: dict


class AgentState(TypedDict, total=False):
    question: str
    user_id: str
    top_k: int
    selected_route: AgentRoute
    selected_tool: str | None
    retrieved_documents: list[RetrievedDocument]
    reasoning_stage: ReasoningStage
    stages: Annotated[list[ReasoningStage], operator.add]
    skill_name: str
    answer: str
    error: str | None

