"""Idempotent LegalArticle indexing using an injected LegalVectorStore."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable

from .models import LegalArticle
from .validator import LegalKnowledgeValidationError, validate_article
from .vector_store import LegalVectorStore

LEGAL_METADATA_FIELDS = (
    "article_id",
    "document_id",
    "law_name",
    "article_number",
    "category",
    "status",
    "effective_date",
    "version",
    "content_hash",
    "source_url",
    "source",
)


def index_articles(
    articles: Iterable[LegalArticle],
    vector_store: LegalVectorStore,
) -> int:
    validated = tuple(validate_article(article) for article in articles)
    if not validated:
        raise ValueError("No legal articles to index")

    counts = Counter(article.id for article in validated)
    duplicates = sorted(
        article_id for article_id, count in counts.items() if count > 1
    )
    if duplicates:
        raise LegalKnowledgeValidationError(
            f"legal index contains duplicate article ids: {', '.join(duplicates)}"
        )

    embedding_texts = [_embedding_text(article) for article in validated]
    embeddings = vector_store.embed_documents(embedding_texts)
    if len(embeddings) != len(validated):
        raise ValueError("Embedding provider returned an unexpected vector count")

    vector_store.upsert(
        ids=[article.id for article in validated],
        documents=[article.content for article in validated],
        embeddings=embeddings,
        metadatas=[_metadata(article) for article in validated],
    )
    return len(validated)


def _embedding_text(article: LegalArticle) -> str:
    return "\n".join(
        (
            article.law_name,
            article.article_number,
            article.title,
            article.content,
        )
    )


def _metadata(article: LegalArticle) -> dict[str, str]:
    return {
        "article_id": article.id,
        "document_id": article.document_id,
        "law_name": article.law_name,
        "article_number": article.article_number,
        "category": article.category,
        "status": article.status,
        "effective_date": article.effective_date,
        "version": article.version,
        "content_hash": article.content_hash,
        "source_url": article.source_url,
        "source": article.source,
    }
