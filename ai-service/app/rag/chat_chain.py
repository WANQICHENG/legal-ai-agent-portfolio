from langchain_core.documents import Document
from starlette.concurrency import run_in_threadpool
from app.rag.retriever import DocumentRetriever
from app.services.llm_service import LLMService

SYSTEM_INSTRUCTIONS = """你是法律合同问答助手。请严格依据检索上下文回答；引用资料编号；证据不足时明确说明；输出不是正式法律意见。"""


class RagChatService:
    def __init__(self, retriever: DocumentRetriever, llm_service: LLMService) -> None:
        self._retriever = retriever
        self._llm_service = llm_service

    async def answer(self, question: str, user_id: str, top_k: int = 5) -> str:
        documents = await run_in_threadpool(self._retriever.search, question, user_id, top_k)
        return await self._llm_service.chat(build_rag_prompt(question, documents))


def build_rag_prompt(question: str, documents: list[Document]) -> str:
    context = _format_context(documents)
    return f"{SYSTEM_INSTRUCTIONS}\n\n检索上下文：\n{context}\n\n用户问题：\n{question}\n\n请给出基于检索上下文的回答："


def _format_context(documents: list[Document]) -> str:
    if not documents:
        return "未检索到可用资料。"
    return "\n\n".join(f"[资料{i}]\n元数据：{_format_metadata(doc.metadata)}\n内容：{doc.page_content.strip()}" for i, doc in enumerate(documents, 1))


def _format_metadata(metadata: dict) -> str:
    return "，".join(f"{key}={value}" for key, value in sorted(metadata.items())) if metadata else "无"

