"""Offline Legal Knowledge dataset foundation; not connected to Agent runtime."""

from .indexer import index_articles
from .loader import load_articles, load_registry
from .models import LegalArticle
from .retriever import LegalArticleResult, LegalRetriever
from .validator import (
    LegalKnowledgeValidationError,
    validate_article,
    validate_dataset,
)
from .vector_store import LegalVectorStore

__all__ = [
    "LegalArticle",
    "LegalArticleResult",
    "LegalKnowledgeValidationError",
    "LegalRetriever",
    "LegalVectorStore",
    "index_articles",
    "load_articles",
    "load_registry",
    "validate_article",
    "validate_dataset",
]
