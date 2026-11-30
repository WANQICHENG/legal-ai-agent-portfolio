from __future__ import annotations

from dataclasses import replace

import pytest

from legal_knowledge.indexer import index_articles
from legal_knowledge.retriever import LegalRetriever
from legal_knowledge.vector_store import LegalVectorStore


def test_retriever_returns_relevant_legal_article(
    legal_store: LegalVectorStore,
    sample_articles,
) -> None:
    index_articles(sample_articles, legal_store)

    results = LegalRetriever(legal_store).search("违约责任", top_k=1)

    assert len(results) == 1
    assert results[0].article_id == "civil-code-article-577"
    assert results[0].article_number == "第五百七十七条"
    assert "违约责任" in results[0].content
    assert isinstance(results[0].score, float)


def test_category_filter_is_applied(
    legal_store: LegalVectorStore,
    sample_articles,
) -> None:
    articles = (
        sample_articles[0],
        replace(
            sample_articles[1],
            id="sample-labor-1",
            category="labor",
        ),
    )
    index_articles(articles, legal_store)

    results = LegalRetriever(legal_store).search(
        "解除",
        top_k=5,
        category="labor",
    )

    assert [result.article_id for result in results] == ["sample-labor-1"]
    assert all(result.metadata["category"] == "labor" for result in results)


def test_status_filter_is_applied(
    legal_store: LegalVectorStore,
    sample_articles,
) -> None:
    articles = (
        sample_articles[0],
        replace(
            sample_articles[1],
            id="sample-repealed-1",
            status="repealed",
        ),
    )
    index_articles(articles, legal_store)

    results = LegalRetriever(legal_store).search(
        "解除",
        top_k=5,
        status="repealed",
    )

    assert [result.article_id for result in results] == ["sample-repealed-1"]
    assert all(result.metadata["status"] == "repealed" for result in results)


def test_combined_category_and_status_filters_are_applied(
    legal_store: LegalVectorStore,
    sample_articles,
) -> None:
    articles = (
        sample_articles[0],
        replace(
            sample_articles[1],
            id="sample-active-labor",
            category="labor",
        ),
        replace(
            sample_articles[2],
            id="sample-repealed-labor",
            category="labor",
            status="repealed",
        ),
    )
    index_articles(articles, legal_store)

    results = LegalRetriever(legal_store).search(
        "违约责任",
        top_k=5,
        category="labor",
        status="repealed",
    )

    assert [result.article_id for result in results] == ["sample-repealed-labor"]


def test_invalid_status_filter_fails_safely(
    legal_store: LegalVectorStore,
) -> None:
    with pytest.raises(ValueError, match="status filter is invalid"):
        LegalRetriever(legal_store).search("合同", status="draft")


def test_retriever_never_queries_contract_collection(
    legal_store: LegalVectorStore,
    sample_articles,
    chroma_client,
) -> None:
    contract_collection = chroma_client.get_or_create_collection(
        name="legal_documents",
        metadata={"hnsw:space": "cosine"},
    )
    contract_collection.add(
        ids=["contract-chunk"],
        documents=["DO NOT RETURN CONTRACT DATA"],
        embeddings=[[0.0, 0.0, 1.0, 0.1]],
        metadatas=[{"document_id": "forbidden"}],
    )
    index_articles(sample_articles, legal_store)

    results = LegalRetriever(legal_store).search("违约责任", top_k=5)

    assert results
    assert all(result.content != "DO NOT RETURN CONTRACT DATA" for result in results)
    assert all(result.metadata.get("document_id") != "forbidden" for result in results)
    assert all("user_id" not in result.metadata for result in results)
    assert legal_store.collection_name == "legal_laws"
