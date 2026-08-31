"""Offline versioned Legal Knowledge foundation."""

from .indexer import index_articles
from .loader import load_articles, load_documents, load_registry
from .models import LegalArticle, LegalDocument, LegalDocumentStatus
from .retriever import LegalArticleResult, LegalRetriever
from .validator import (
    LegalKnowledgeValidationError,
    validate_article,
    validate_dataset,
    validate_document,
    validate_documents,
)
from .vector_store import LegalVectorStore

__all__ = [
    "LegalArticle",
    "LegalArticleResult",
    "LegalDocument",
    "LegalDocumentStatus",
    "LegalKnowledgeValidationError",
    "LegalRetriever",
    "LegalVectorStore",
    "index_articles",
    "load_articles",
    "load_documents",
    "load_registry",
    "validate_article",
    "validate_dataset",
    "validate_document",
    "validate_documents",
]
