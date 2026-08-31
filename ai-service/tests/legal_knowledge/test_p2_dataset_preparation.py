from __future__ import annotations

import hashlib
import json
from pathlib import Path
from urllib.parse import urlparse

from legal_knowledge.loader import load_articles, load_documents


DATASET_ROOT = (
    Path(__file__).resolve().parents[2] / "legal_knowledge" / "datasets"
)
CATALOG_PATH = DATASET_ROOT / "catalog.json"
REGISTRY_PATH = DATASET_ROOT / "registry.json"
EXPECTED_COUNTS = {
    "civil-code-contract-v1": 10,
    "personal-information-protection-law-v1": 3,
    "data-security-law-v1": 3,
}
FORBIDDEN_KEYS = {
    "user_id",
    "jwt",
    "token",
    "password",
    "contract_text",
    "customer_data",
}


def _load_json(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def _catalog_entries() -> list[dict[str, object]]:
    payload = _load_json(CATALOG_PATH)
    datasets = payload["datasets"]
    assert isinstance(datasets, list)
    return datasets


def _walk_keys(value: object) -> set[str]:
    if isinstance(value, dict):
        keys = {str(key) for key in value}
        for item in value.values():
            keys.update(_walk_keys(item))
        return keys
    if isinstance(value, list):
        keys: set[str] = set()
        for item in value:
            keys.update(_walk_keys(item))
        return keys
    return set()


def test_verified_dataset_catalog_and_registry_are_consistent() -> None:
    catalog = _catalog_entries()
    registry = _load_json(REGISTRY_PATH)

    assert {entry["id"] for entry in catalog} == set(EXPECTED_COUNTS)
    assert {source["id"] for source in registry["sources"]} == set(EXPECTED_COUNTS)

    catalog_paths = {str(entry["path"]) for entry in catalog}
    registry_paths = {
        str(path)
        for source in registry["sources"]
        for path in source["articles"]
    }
    assert registry_paths == catalog_paths
    assert all(entry["status"] == "READY" for entry in catalog)
    assert all(entry["source"] == "official" for entry in catalog)
    assert all(
        entry["article_count"] == EXPECTED_COUNTS[str(entry["id"])]
        for entry in catalog
    )


def test_verified_datasets_validate_with_p2_models() -> None:
    document_ids: set[str] = set()
    article_ids: set[str] = set()
    total_articles = 0

    for entry in _catalog_entries():
        dataset_path = DATASET_ROOT / str(entry["path"])
        raw = _load_json(dataset_path)
        documents = load_documents(dataset_path)
        articles = load_articles(dataset_path)

        assert raw["sample_only"] is False
        assert len(documents) == 1
        assert len(articles) == EXPECTED_COUNTS[str(entry["id"])]
        total_articles += len(articles)

        document = documents[0]
        assert document.title
        assert document.issuing_authority
        assert document.source_url
        assert document.version == "1.0"
        assert document.status.value == "EFFECTIVE"
        assert urlparse(document.source_url).hostname == "www.cac.gov.cn"
        assert document.id not in document_ids
        document_ids.add(document.id)

        for article in articles:
            assert article.article_number
            assert article.content
            assert article.document_id == document.id
            assert article.source_url == document.source_url
            assert len(article.content_hash) == 64
            assert article.id not in article_ids
            article_ids.add(article.id)

    assert total_articles == 16


def test_provenance_snapshots_and_hashes_are_reproducible() -> None:
    for entry in _catalog_entries():
        dataset_path = DATASET_ROOT / str(entry["path"])
        raw = _load_json(dataset_path)
        document = raw["documents"][0]
        snapshot_path = (DATASET_ROOT / document["source_snapshot"]).resolve()

        assert snapshot_path.is_relative_to(DATASET_ROOT.resolve())
        assert snapshot_path.is_file()
        snapshot_bytes = snapshot_path.read_bytes()
        assert snapshot_bytes.endswith(b"\n")
        assert not snapshot_bytes.endswith(b"\n\n")
        assert hashlib.sha256(snapshot_bytes).hexdigest() == document["content_hash"]

        snapshot_text = snapshot_bytes.decode("utf-8")
        for article in raw["articles"]:
            content = article["content"]
            assert hashlib.sha256(content.encode("utf-8")).hexdigest() == article[
                "content_hash"
            ]
            assert article["article_number"] in snapshot_text
            assert content in snapshot_text


def test_verified_datasets_contain_no_forbidden_data_fields() -> None:
    payloads = [_load_json(CATALOG_PATH), _load_json(REGISTRY_PATH)]
    payloads.extend(
        _load_json(DATASET_ROOT / str(entry["path"]))
        for entry in _catalog_entries()
    )

    for payload in payloads:
        assert _walk_keys(payload).isdisjoint(FORBIDDEN_KEYS)
