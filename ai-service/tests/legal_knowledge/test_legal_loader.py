from __future__ import annotations

import json
from pathlib import Path

import pytest

from legal_knowledge.loader import (
    LegalKnowledgeLoadError,
    load_articles,
    load_registry,
)
from legal_knowledge.registry import SAMPLE_CIVIL_CODE_PATH
from legal_knowledge.validator import validate_dataset


def test_registry_can_be_loaded() -> None:
    registry = load_registry()

    assert registry["version"] == "1.0"
    assert registry["sources"] == [
        {
            "id": "civil-code-contract",
            "name": "中华人民共和国民法典合同编",
            "status": "active",
            "articles": ["laws/civil_code_contract.json"],
        }
    ]


def test_sample_dataset_loads_and_validates() -> None:
    raw_dataset = json.loads(SAMPLE_CIVIL_CODE_PATH.read_text(encoding="utf-8"))
    validated = validate_dataset(raw_dataset)
    loaded = load_articles()

    assert raw_dataset["sample_only"] is True
    assert loaded == validated
    assert len(loaded) == 3
    assert {article.category for article in loaded} == {"contract"}
    assert all(article.content.strip() for article in loaded)


def test_malformed_json_fails_without_repair(tmp_path: Path) -> None:
    path = tmp_path / "invalid.json"
    path.write_text('{"dataset_id":', encoding="utf-8")

    with pytest.raises(LegalKnowledgeLoadError, match="invalid JSON"):
        load_articles(path)
