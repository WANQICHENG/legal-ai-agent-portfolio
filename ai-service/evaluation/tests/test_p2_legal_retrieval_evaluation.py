from __future__ import annotations

import json
from pathlib import Path
import sys

AI_SERVICE_ROOT = Path(__file__).resolve().parents[2]
REPOSITORY_ROOT = AI_SERVICE_ROOT.parent
for root in (REPOSITORY_ROOT, AI_SERVICE_ROOT):
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

from evaluation.legal_retrieval_eval import (
    load_legal_retrieval_cases,
    run_legal_retrieval_evaluation,
)
from legal_knowledge.retrieval_models import (
    LegalProvenance,
    LegalRetrievalResult,
)


DATASET_PATH = (
    REPOSITORY_ROOT
    / "evaluation"
    / "datasets"
    / "legal_agent"
    / "legal_retrieval_cases.json"
)


class GoldEchoRetriever:
    def __init__(self, cases, *, wrong_law: bool = False) -> None:
        self._cases = {case.question: case for case in cases}
        self._wrong_law = wrong_law

    def search_legal(self, request):
        case = self._cases[request.query_text]
        article_id = case.expected_article_ids[0]
        law_name = "错误法律" if self._wrong_law else case.expected_laws[0]
        metadata = {
            "article_id": article_id,
            "document_id": "verified-document",
            "law_name": law_name,
            "category": case.expected_category,
            "version": case.expected_version,
            "content_hash": "a" * 64,
            "source_url": "https://www.npc.gov.cn/verified",
        }
        return [
            LegalRetrievalResult(
                article_id=article_id,
                document_id="verified-document",
                score=1.0,
                metadata=metadata,
                provenance=LegalProvenance(
                    article_id=article_id,
                    document_id="verified-document",
                    version=case.expected_version,
                    content_hash="a" * 64,
                    source_url="https://www.npc.gov.cn/verified",
                ),
            )
        ]


def test_retrieval_dataset_loads_ten_sample_only_cases() -> None:
    version, cases = load_legal_retrieval_cases(DATASET_PATH)

    assert version == "p2.5-v1"
    assert len(cases) == 10
    assert all(case.expected_article_ids for case in cases)
    assert all(case.expected_laws for case in cases)


def test_perfect_retrieval_metrics_and_report_are_deterministic(
    tmp_path: Path,
) -> None:
    _, cases = load_legal_retrieval_cases(DATASET_PATH)
    output = tmp_path / "latest_legal_retrieval.json"

    report = run_legal_retrieval_evaluation(
        GoldEchoRetriever(cases),
        DATASET_PATH,
        output,
    )

    assert report.cases == 10
    assert report.metrics == {
        "article_recall_at_k": 1.0,
        "law_accuracy": 1.0,
        "version_accuracy": 1.0,
        "wrong_law_rate": 0.0,
        "citation_source_accuracy": 1.0,
    }
    payload = json.loads(output.read_text(encoding="utf-8"))
    serialized = json.dumps(payload, ensure_ascii=False)
    assert "question" not in serialized
    assert "prompt" not in serialized
    assert "content" not in serialized


def test_wrong_law_is_counted_without_changing_article_recall(
    tmp_path: Path,
) -> None:
    _, cases = load_legal_retrieval_cases(DATASET_PATH)

    report = run_legal_retrieval_evaluation(
        GoldEchoRetriever(cases, wrong_law=True),
        DATASET_PATH,
        tmp_path / "wrong-law.json",
    )

    assert report.metrics["article_recall_at_k"] == 1.0
    assert report.metrics["law_accuracy"] == 0.0
    assert report.metrics["wrong_law_rate"] == 1.0
    assert report.metrics["version_accuracy"] == 1.0
    assert report.metrics["citation_source_accuracy"] == 1.0
