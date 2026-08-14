from fastapi import APIRouter, Depends
from starlette.concurrency import run_in_threadpool

from app.api.rag_chat import get_retriever
from app.core.security import get_internal_user_id
from app.rag.retriever import DocumentRetriever
from app.schemas.rag_debug import RagDebugSearchItem, RagDebugSearchRequest, RagDebugSearchResponse

router = APIRouter(prefix="/rag", tags=["rag-debug"])


@router.post("/search/debug", response_model=RagDebugSearchResponse)
async def debug_search(
    request: RagDebugSearchRequest,
    user_id: str = Depends(get_internal_user_id),
    retriever: DocumentRetriever = Depends(get_retriever),
) -> RagDebugSearchResponse:
    results = await run_in_threadpool(retriever.search_with_score, request.query, user_id, request.top_k)
    return RagDebugSearchResponse(query=request.query, top_k=request.top_k, results=[RagDebugSearchItem(score=item.score, content=item.document.page_content, metadata=item.document.metadata) for item in results])
