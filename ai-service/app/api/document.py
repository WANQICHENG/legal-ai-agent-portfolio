"""Internal, header-scoped document ingestion and vector search endpoints."""

from functools import lru_cache
import logging

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from starlette.concurrency import run_in_threadpool

from app.core.config import get_settings
from app.core.security import get_internal_user_id
from app.rag.embeddings import get_embedding_model
from app.rag.loader import DocumentLoadError
from app.rag.retriever import DocumentRetriever
from app.rag.vector_store import ChromaVectorStore
from app.schemas.document import DocumentDeleteResponse, DocumentSearchRequest, DocumentSearchResult, DocumentSummary, DocumentUploadResponse
from app.services.document_processing_service import DocumentProcessingService

router = APIRouter(prefix="/documents", tags=["documents"])
logger = logging.getLogger(__name__)


@lru_cache
def get_vector_store() -> ChromaVectorStore:
    settings = get_settings()
    return ChromaVectorStore(settings.vector_db_path, get_embedding_model())


@router.get("", response_model=list[DocumentSummary])
async def list_documents(user_id: str = Depends(get_internal_user_id), vector_store: ChromaVectorStore = Depends(get_vector_store)) -> list[DocumentSummary]:
    documents = await run_in_threadpool(vector_store.list_documents, user_id)
    return [DocumentSummary(document_id=item.document_id, user_id=item.user_id, filename=item.filename, uploaded_at=item.uploaded_at, chunk_count=item.chunk_count) for item in documents]


@router.post("/upload", response_model=DocumentUploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    document_id: str | None = Form(default=None),
    user_id: str = Depends(get_internal_user_id),
    vector_store: ChromaVectorStore = Depends(get_vector_store),
) -> DocumentUploadResponse:
    filename = file.filename or ""
    content = await file.read()
    await file.close()
    try:
        stored_id, chunk_count = await DocumentProcessingService(vector_store).process(
            filename=filename,
            content=content,
            user_id=user_id,
            document_id=document_id,
        )
    except DocumentLoadError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return DocumentUploadResponse(document_id=stored_id, filename=filename, chunks=chunk_count)


@router.delete("/{document_id}", response_model=DocumentDeleteResponse)
async def delete_document(document_id: str, user_id: str = Depends(get_internal_user_id), vector_store: ChromaVectorStore = Depends(get_vector_store)) -> DocumentDeleteResponse:
    try:
        deleted_chunks = await run_in_threadpool(
            vector_store.delete_document,
            document_id,
            user_id,
        )
    except Exception as exc:
        logger.error(
            "Vector document deletion failed (error_type=%s)",
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Document deletion temporarily unavailable",
        ) from exc
    if deleted_chunks == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    return DocumentDeleteResponse(document_id=document_id, deleted_chunks=deleted_chunks)


@router.post("/search", response_model=list[DocumentSearchResult])
async def search_documents(request: DocumentSearchRequest, user_id: str = Depends(get_internal_user_id), vector_store: ChromaVectorStore = Depends(get_vector_store)) -> list[DocumentSearchResult]:
    documents = await run_in_threadpool(DocumentRetriever(vector_store).search, request.query, user_id)
    return [DocumentSearchResult(content=item.page_content, metadata=item.metadata) for item in documents]
