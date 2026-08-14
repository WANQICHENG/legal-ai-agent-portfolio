"""Tools available to the LangGraph agent."""

from langchain_core.tools import BaseTool, StructuredTool
from app.rag.retriever import DocumentRetriever


def create_rag_retriever_tool(retriever: DocumentRetriever) -> BaseTool:
    def search_documents(query: str, user_id: str, top_k: int = 5) -> list[dict]:
        """Search only the requesting user's uploaded legal documents."""
        documents = retriever.search(query=query, user_id=user_id, limit=top_k)
        return [{"content": item.page_content, "metadata": item.metadata} for item in documents]
    return StructuredTool.from_function(func=search_documents, name="search_legal_documents", description="Search user-owned contract evidence with mandatory user isolation.")

