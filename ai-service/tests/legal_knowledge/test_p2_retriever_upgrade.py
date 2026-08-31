from __future__ import annotations

from dataclasses import asdict, replace

import pytest

from legal_knowledge.indexer import index_articles
from legal_knowledge.intent_mapper import map_legal_intent
from legal_knowledge.legal_ranker import rank_legal_articles
from legal_knowledge.retrieval_models import (
    LegalIntent,
    LegalRetrievalConfig,
    LegalRetrievalQuery,
)
from legal_knowledge.retriever import LegalArticleResult, LegalRetriever


@pytest.mark.parametrize(
    ("query", "expected"),
    (
        ("付款期限和支付风险", LegalIntent.PAYMENT),
        ("违约责任如何承担", LegalIntent.BREACH),
        ("合同解除条件", LegalIntent.TERMINATION),
        ("责任限制和损害赔偿", LegalIntent.LIABILITY),
        ("保密义务与泄露", LegalIntent.CONFIDENTIALITY),
        ("知识产权归属", LegalIntent.IP),
        ("个人信息处理义务", LegalIntent.DATA_PROTECTION),
    ),
)
def test_supported_legal_intents_are_deterministic(query, expected) -> None:
    profile = map_legal_intent(query)

    assert profile.intent == expected


def test_termination_intent_maps_to_real_vector_metadata() -> None:
    profile = map_legal_intent("解除合同")

    assert profile.intent == LegalIntent.TERMINATION
    assert profile.categories == ("contract",)
    assert profile.preferred_laws == ("中华人民共和国民法典",)


def test_metadata_filter_limits_data_protection_scope(
    legal_store,
    sample_articles,
) -> None:
    contract = sample_articles[0]
    privacy = replace(
        sample_articles[1],
        id="pipl-article-21",
        document_id="pipl",
        law_name="中华人民共和国个人信息保护法",
        article_number="第二十一条",
        content="个人信息处理者委托处理个人信息应当约定保护措施。",
        category="privacy",
    )
    index_articles((contract, privacy), legal_store)

    results = LegalRetriever(legal_store).search_legal(
        LegalRetrievalQuery(
            query_text="个人信息处理义务",
            legal_intent=LegalIntent.DATA_PROTECTION,
            top_k=5,
        )
    )

    assert [result.article_id for result in results] == ["pipl-article-21"]
    assert all(result.metadata["category"] == "privacy" for result in results)


def test_hybrid_ranking_uses_keyword_and_metadata_scores() -> None:
    profile = map_legal_intent("违约责任如何承担")
    config = LegalRetrievalConfig()
    relevant = _candidate(
        "article-577",
        "当事人不履行合同义务，应当承担违约责任。",
        category="contract",
        law_name="中华人民共和国民法典",
        score=0.5,
    )
    unrelated = _candidate(
        "article-other",
        "其他制度说明。",
        category="contract",
        law_name="中华人民共和国民法典",
        score=0.5,
    )

    ranked = rank_legal_articles(
        (unrelated, relevant),
        query_text="违约责任如何承担",
        profile=profile,
        config=config,
    )

    assert ranked[0].result.article_id == "article-577"
    assert ranked[0].keyword_score > ranked[1].keyword_score
    assert ranked[0].final_score > ranked[1].final_score


def test_version_and_provenance_are_preserved(
    legal_store,
    sample_articles,
) -> None:
    index_articles(sample_articles, legal_store)

    result = LegalRetriever(legal_store).search_legal(
        LegalRetrievalQuery(
            query_text="违约责任",
            legal_intent=LegalIntent.BREACH,
            top_k=1,
        )
    )[0]

    assert result.article_id == result.provenance.article_id
    assert result.document_id == result.provenance.document_id
    assert result.metadata["version"] == result.provenance.version
    assert result.metadata["content_hash"] == result.provenance.content_hash
    assert result.metadata["source_url"] == result.provenance.source_url
    assert "content" not in asdict(result)


def test_law_scope_filter_is_applied(legal_store, sample_articles) -> None:
    index_articles(sample_articles, legal_store)

    results = LegalRetriever(legal_store).search_legal(
        LegalRetrievalQuery(
            query_text="违约责任",
            legal_intent=LegalIntent.BREACH,
            law_scope=("不存在的法律",),
            top_k=5,
        )
    )

    assert results == []


def test_query_validation_rejects_unsupported_or_invalid_input() -> None:
    with pytest.raises(ValueError, match="outside the supported"):
        map_legal_intent("一般问题")
    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        LegalRetrievalQuery(
            query_text="违约",
            effective_date="2026/01/01",
        )


def _candidate(
    article_id: str,
    content: str,
    *,
    category: str,
    law_name: str,
    score: float,
) -> LegalArticleResult:
    return LegalArticleResult(
        article_id=article_id,
        law_name=law_name,
        article_number="第五百七十七条",
        content=content,
        score=score,
        metadata={
            "article_id": article_id,
            "document_id": "document-1",
            "law_name": law_name,
            "article_number": "第五百七十七条",
            "category": category,
            "status": "active",
            "effective_date": "2021-01-01",
            "version": "1.0",
            "content_hash": "0" * 64,
            "source_url": "https://www.npc.gov.cn/source",
            "source": "official",
        },
    )
