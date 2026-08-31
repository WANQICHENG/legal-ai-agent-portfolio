from __future__ import annotations

import pytest

from legal_knowledge.indexer import LEGAL_METADATA_FIELDS, index_articles
from legal_knowledge.vector_store import LEGAL_COLLECTION_NAME, LegalVectorStore


def test_legal_article_is_written_with_expected_metadata(
    legal_store: LegalVectorStore,
    sample_articles,
) -> None:
    indexed = index_articles(sample_articles, legal_store)
    stored = legal_store.get(ids=[sample_articles[0].id])

    assert indexed == 3
    assert legal_store.count == 3
    assert stored["documents"] == [sample_articles[0].content]
    metadata = stored["metadatas"][0]
    assert set(metadata) == set(LEGAL_METADATA_FIELDS)
    assert metadata == {
        "article_id": sample_articles[0].id,
        "document_id": sample_articles[0].document_id,
        "law_name": sample_articles[0].law_name,
        "article_number": sample_articles[0].article_number,
        "category": sample_articles[0].category,
        "status": sample_articles[0].status,
        "effective_date": sample_articles[0].effective_date,
        "version": sample_articles[0].version,
        "content_hash": sample_articles[0].content_hash,
        "source_url": sample_articles[0].source_url,
        "source": sample_articles[0].source,
    }
    assert "user_id" not in metadata


def test_legal_laws_collection_is_created(
    legal_store: LegalVectorStore,
    chroma_client,
) -> None:
    collection_names = {
        item.name if hasattr(item, "name") else str(item)
        for item in chroma_client.list_collections()
    }

    assert legal_store.collection_name == LEGAL_COLLECTION_NAME
    assert collection_names == {"legal_laws"}


def test_repeated_index_is_idempotent(
    legal_store: LegalVectorStore,
    sample_articles,
) -> None:
    assert index_articles(sample_articles, legal_store) == 3
    assert index_articles(sample_articles, legal_store) == 3

    assert legal_store.count == 3


def test_empty_index_input_fails_safely(
    legal_store: LegalVectorStore,
) -> None:
    with pytest.raises(ValueError, match="No legal articles to index"):
        index_articles([], legal_store)
