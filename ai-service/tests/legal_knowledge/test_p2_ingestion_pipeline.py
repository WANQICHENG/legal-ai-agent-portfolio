from __future__ import annotations

import inspect
import json
from pathlib import Path

import pytest

from legal_knowledge import ingestion
from legal_knowledge.ingestion import main
from legal_knowledge.parser import (
    parse_dataset_file,
    parse_dataset_files,
    parse_registered_datasets,
)
from legal_knowledge.registry import DATASETS_ROOT
from legal_knowledge.validator import LegalDatasetPipelineError


VERIFIED_ROOT = DATASETS_ROOT / "laws" / "verified"
CIVIL_CODE_PATH = VERIFIED_ROOT / "civil_code_contract_v1.json"
VERIFIED_PATHS = (
    CIVIL_CODE_PATH,
    VERIFIED_ROOT / "personal_information_protection_law_v1.json",
    VERIFIED_ROOT / "data_security_law_v1.json",
)


def _payload(path: Path = CIVIL_CODE_PATH) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_payload(tmp_path: Path, payload: dict[str, object]) -> Path:
    path = tmp_path / "renamed-dataset.json"
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return path


def _issue_codes(exc: LegalDatasetPipelineError) -> set[str]:
    return {issue.code for issue in exc.issues}


def test_single_file_parser_uses_payload_ids_not_filename() -> None:
    bundle = parse_dataset_file(CIVIL_CODE_PATH)

    assert len(bundle.documents) == 1
    assert len(bundle.articles) == 10
    assert bundle.documents[0].id == "cn-civil-code-2020-contract-v1"
    assert bundle.articles[0].id.startswith(bundle.documents[0].id)
    assert all(
        article.document_id == bundle.documents[0].id
        for article in bundle.articles
    )


def test_multiple_files_and_registry_create_one_bundle() -> None:
    explicit = parse_dataset_files(VERIFIED_PATHS)
    registered = parse_registered_datasets()

    assert len(explicit.documents) == 3
    assert len(explicit.articles) == 16
    assert explicit == registered
    assert all(document.source_url for document in explicit.documents)
    assert all(article.content_hash for article in explicit.articles)


def test_missing_required_field_is_structured_schema_error(tmp_path: Path) -> None:
    payload = _payload()
    del payload["articles"][0]["content"]
    path = _write_payload(tmp_path, payload)

    with pytest.raises(LegalDatasetPipelineError) as captured:
        parse_dataset_file(path)

    assert "SCHEMA_VALIDATION" in _issue_codes(captured.value)
    issue = captured.value.issues[0]
    assert issue.level == "ERROR"
    assert issue.object_type == "ARTICLE"


def test_article_hash_mismatch_is_rejected(tmp_path: Path) -> None:
    payload = _payload()
    article_id = payload["articles"][0]["id"]
    payload["articles"][0]["content"] += "tampered"
    path = _write_payload(tmp_path, payload)

    with pytest.raises(LegalDatasetPipelineError) as captured:
        parse_dataset_file(path)

    issues = [
        issue
        for issue in captured.value.issues
        if issue.code == "HASH_MISMATCH"
    ]
    assert len(issues) == 1
    assert issues[0].object_type == "ARTICLE"
    assert issues[0].object_id == article_id
    assert "tampered" not in issues[0].message


def test_document_snapshot_hash_mismatch_is_rejected(tmp_path: Path) -> None:
    payload = _payload()
    payload["documents"][0]["content_hash"] = "0" * 64
    path = _write_payload(tmp_path, payload)

    with pytest.raises(LegalDatasetPipelineError) as captured:
        parse_dataset_file(path)

    assert any(
        issue.code == "HASH_MISMATCH" and issue.object_type == "DOCUMENT"
        for issue in captured.value.issues
    )


def test_orphan_article_is_rejected(tmp_path: Path) -> None:
    payload = _payload()
    article_id = payload["articles"][0]["id"]
    payload["articles"][0]["document_id"] = "missing-document"
    path = _write_payload(tmp_path, payload)

    with pytest.raises(LegalDatasetPipelineError) as captured:
        parse_dataset_file(path)

    issue = next(
        issue
        for issue in captured.value.issues
        if issue.code == "ORPHAN_ARTICLE"
    )
    assert issue.object_id == article_id


def test_duplicate_ids_and_composite_versions_are_rejected(tmp_path: Path) -> None:
    payload = _payload()
    payload["articles"].append(dict(payload["articles"][0]))
    path = _write_payload(tmp_path, payload)

    with pytest.raises(LegalDatasetPipelineError) as captured:
        parse_dataset_file(path)

    codes = _issue_codes(captured.value)
    assert "DUPLICATE_ARTICLE_ID" in codes
    assert "DUPLICATE_ARTICLE_VERSION" in codes


def test_validate_only_cli_reports_ready(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--validate-only"]) == 0

    output = capsys.readouterr().out
    assert "Legal Dataset Validation" in output
    assert "Documents: 3" in output
    assert "Articles: 16" in output
    assert "Hash: PASS" in output
    assert "Result: READY" in output


def test_dry_run_cli_never_indexes(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--dry-run"]) == 0

    output = capsys.readouterr().out
    assert "Estimated Vectors: 16" in output
    assert "Target Collection: legal_laws" in output
    assert "Index Created: NO" in output
    assert "Ready: YES" in output

    source = inspect.getsource(ingestion)
    assert "vector_store" not in source
    assert "index_articles" not in source
    assert "chromadb" not in source
    assert "embedding" not in source.lower()


def test_cli_failure_outputs_only_structured_issues(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    payload = _payload()
    payload["articles"][0]["content"] += "private-marker"
    path = _write_payload(tmp_path, payload)

    assert main(["--validate-only", "--dataset", str(path)]) == 1
    report = json.loads(capsys.readouterr().out)

    assert report["result"] == "NOT_READY"
    assert report["issues"][0]["code"] == "HASH_MISMATCH"
    assert "private-marker" not in json.dumps(report, ensure_ascii=False)
