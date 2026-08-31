from __future__ import annotations

import json
from pathlib import Path
import sys

import pytest


AI_SERVICE_ROOT = Path(__file__).resolve().parents[2]
REPOSITORY_ROOT = AI_SERVICE_ROOT.parent
for root in (REPOSITORY_ROOT, AI_SERVICE_ROOT):
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

from evaluation.legal_agent_benchmark import run_legal_agent_benchmark
from evaluation.legal_citation_eval import score_legal_citations
from evaluation.legal_reasoning_eval import (
    authority_set_similarity,
    score_legal_reasoning,
)
from evaluation.legal_retrieval_benchmark import score_legal_retrieval


DATASET = (
    REPOSITORY_ROOT
    / "evaluation"
    / "datasets"
    / "legal_agent"
    / "legal_agent_cases_v2.json"
)
OBSERVATIONS = (
    REPOSITORY_ROOT
    / "evaluation"
    / "datasets"
    / "legal_agent"
    / "legal_agent_baseline_v2.json"
)
KNOWLEDGE = (
    AI_SERVICE_ROOT / "legal_knowledge" / "datasets" / "laws" / "verified"
)
ARTICLE = {
    "id": "article-1",
    "law_name": "法律甲",
    "article_number": "第一条",
    "version": "1.0",
    "source_url": "https://example.gov.cn/law",
    "content_hash": "a" * 64,
}
CITATION = {
    "article_id": "article-1",
    "law_name": "法律甲",
    "article_number": "第一条",
    "version": "1.0",
    "source_url": "https://example.gov.cn/law",
    "content_hash": "a" * 64,
}


def test_v2_dataset_supports_multiple_laws_and_articles() -> None:
    payload = json.loads(DATASET.read_text(encoding="utf-8"))

    assert payload["sample_only"] is True
    assert payload["version"] == "p2.6-v1"
    data_case = next(
        case
        for case in payload["cases"]
        if case["id"] == "legal-agent-data-protection-001"
    )
    assert len(data_case["expected_authorities"]) == 2
    assert sum(
        len(authority["article_numbers"])
        for authority in data_case["expected_authorities"]
    ) == 3


def test_retrieval_recall_precision_and_wrong_authority_rate() -> None:
    expected = [
        {"law_name": "法律甲", "article_numbers": ["第一条", "第二条"]},
        {"law_name": "法律乙", "article_numbers": ["第三条"]},
    ]
    retrieved = [
        {"law_name": "法律甲", "article_number": "第一条"},
        {"law_name": "法律乙", "article_number": "第三条"},
        {"law_name": "错误法律", "article_number": "第九条"},
    ]

    metrics = score_legal_retrieval(expected, retrieved, top_k=5)

    assert metrics.article_recall_at_k == pytest.approx(2 / 3)
    assert metrics.authority_recall == 1.0
    assert metrics.precision == pytest.approx(2 / 3)
    assert metrics.wrong_authority_rate == pytest.approx(1 / 3)


def test_citation_requires_exact_version_source_and_hash() -> None:
    knowledge = {"article-1": ARTICLE}

    assert score_legal_citations([CITATION], knowledge).citation_integrity == 1.0
    for field, wrong in (
        ("article_number", "第二条"),
        ("version", "1.1"),
        ("source_url", "https://example.gov.cn/wrong"),
        ("content_hash", "b" * 64),
    ):
        invalid = dict(CITATION)
        invalid[field] = wrong
        metrics = score_legal_citations([invalid], knowledge)
        assert metrics.citation_integrity == 0.0


def test_unknown_legal_citation_is_an_unsupported_claim() -> None:
    issues = [
        {
            "risk": "存在法律责任风险",
            "suggestion": "补充约定",
            "legal_claim": True,
            "evidence": [
                {"page": 1, "quote": "sample-only evidence"}
            ],
            "legal_citations": [
                {
                    **CITATION,
                    "article_id": "not-in-knowledge",
                }
            ],
        }
    ]

    metrics = score_legal_reasoning(
        issues,
        ["risk", "contract_evidence", "legal_basis", "recommendation"],
        [],
        {"article-1": ARTICLE},
    )

    assert metrics.grounding_score == 1.0
    assert metrics.unsupported_claim_rate == 1.0


def test_three_run_authority_consistency_uses_exact_sets() -> None:
    second = {**CITATION, "article_number": "第二条"}

    assert authority_set_similarity([[CITATION], [CITATION], [CITATION]]) == 1.0
    assert authority_set_similarity([[CITATION], [CITATION], [second]]) == pytest.approx(
        1 / 3
    )


def test_legal_agent_benchmark_generates_safe_grouped_report(
    tmp_path: Path,
) -> None:
    output = tmp_path / "latest_legal_agent_benchmark.json"

    report = run_legal_agent_benchmark(
        DATASET,
        OBSERVATIONS,
        KNOWLEDGE,
        output,
    )

    assert report.cases == 4
    assert report.metrics["retrieval"]["article_recall_at_k"] == 1.0
    assert report.metrics["citation"]["citation_integrity"] == 1.0
    assert report.metrics["reasoning"]["grounding_score"] == 1.0
    assert report.metrics["reasoning"]["unsupported_claim_rate"] == 0.0
    assert report.metrics["consistency"]["authority_set_similarity"] == 1.0
    serialized = output.read_text(encoding="utf-8").casefold()
    for forbidden in (
        "question",
        "prompt",
        "quote",
        "contract_text",
        "model_output",
        "jwt",
        "token",
        "password",
        "user_id",
    ):
        assert forbidden not in serialized
