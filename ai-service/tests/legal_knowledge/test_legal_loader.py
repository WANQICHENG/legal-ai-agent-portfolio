from __future__ import annotations

import json
from pathlib import Path

import pytest

from legal_knowledge.loader import (
    LegalKnowledgeLoadError,
    load_articles,
    load_documents,
    load_registry,
)
from legal_knowledge.registry import SAMPLE_CIVIL_CODE_PATH
from legal_knowledge.validator import validate_dataset


def test_registry_can_be_loaded() -> None:
    registry = load_registry()

    assert registry["version"] == "2.0"
    assert registry["sources"] == [
        {
            "id": "civil-code-contract-v1",
            "name": "中华人民共和国民法典（合同编选定条文）",
            "status": "active",
            "articles": ["laws/verified/civil_code_contract_v1.json"],
        },
        {
            "id": "personal-information-protection-law-v1",
            "name": "中华人民共和国个人信息保护法（选定条文）",
            "status": "active",
            "articles": [
                "laws/verified/personal_information_protection_law_v1.json"
            ],
        },
        {
            "id": "data-security-law-v1",
            "name": "中华人民共和国数据安全法（选定条文）",
            "status": "active",
            "articles": ["laws/verified/data_security_law_v1.json"],
        },
    ]


def test_sample_dataset_loads_and_validates() -> None:
    raw_dataset = json.loads(SAMPLE_CIVIL_CODE_PATH.read_text(encoding="utf-8"))
    validated = validate_dataset(raw_dataset)
    loaded = load_articles()
    documents = load_documents()

    assert raw_dataset["sample_only"] is True
    assert raw_dataset["version"] == "2.0"
    assert loaded == validated
    assert len(documents) == 1
    assert documents[0].id == "civil-code-contract-document-sample-v1"
    assert documents[0].version == "1.0"
    assert len(loaded) == 3
    assert {article.category for article in loaded} == {"contract"}
    assert {article.document_id for article in loaded} == {documents[0].id}
    assert all(article.content.strip() for article in loaded)
    assert all(article.content_hash for article in loaded)
    assert all(article.source_url.startswith("https://") for article in loaded)


def test_malformed_json_fails_without_repair(tmp_path: Path) -> None:
    path = tmp_path / "invalid.json"
    path.write_text('{"dataset_id":', encoding="utf-8")

    with pytest.raises(LegalKnowledgeLoadError, match="invalid JSON"):
        load_articles(path)
