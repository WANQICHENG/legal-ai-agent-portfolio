"""Execute the five controlled P3.10 product scenarios and write a safe report."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from time import monotonic, sleep
from typing import Any
from uuid import uuid4

import httpx


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = (
    ROOT / "evaluation/datasets/scene_skills/runtime_validation_cases.json"
)
DEFAULT_FIXTURES = (
    ROOT / "evaluation/datasets/scene_skills/runtime_fixtures"
)
DEFAULT_REPORT = (
    ROOT / "evaluation/reports/latest_skill_runtime_validation.json"
)
DEFAULT_TRACE = Path("/tmp/p3_10_runtime_trace.jsonl")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--execute-real-runtime", action="store_true")
    parser.add_argument("--backend-url", default="http://127.0.0.1:8080")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--fixtures", type=Path, default=DEFAULT_FIXTURES)
    parser.add_argument("--trace", type=Path, default=DEFAULT_TRACE)
    parser.add_argument("--output", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--task-timeout-seconds", type=int, default=300)
    parser.add_argument("--case-id")
    args = parser.parse_args()
    if not args.execute_real_runtime:
        raise SystemExit("real runtime execution requires --execute-real-runtime")

    manifest = _load_manifest(args.manifest)
    selected_cases = manifest["cases"]
    if args.case_id is not None:
        selected_cases = [
            case for case in selected_cases if case["case_id"] == args.case_id
        ]
        if not selected_cases:
            raise SystemExit(f"unknown case id: {args.case_id}")
    started_at = datetime.now(timezone.utc)
    with httpx.Client(base_url=args.backend_url, timeout=30, trust_env=False) as client:
        token = _create_ephemeral_test_session(client)
        headers = {"Authorization": f"Bearer {token}"}
        results = []
        for case in selected_cases:
            result = _execute_case(
                client=client,
                headers=headers,
                case=case,
                fixture_directory=args.fixtures,
                trace_path=args.trace,
                timeout_seconds=args.task_timeout_seconds,
            )
            results.append(result)
            print(
                f"{case['case_id']} status={result['status']} "
                f"attempt=1 duration_seconds={result['duration_seconds']}"
            )

    report = _build_report(manifest, results, started_at)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report["metrics"], ensure_ascii=False, sort_keys=True))
    print(f"report={args.output}")


def _load_manifest(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    cases = payload.get("cases")
    if payload.get("sample_only") is not True or not isinstance(cases, list):
        raise ValueError("runtime validation manifest must be sample_only")
    if len(cases) != 5 or len({case.get("case_id") for case in cases}) != 5:
        raise ValueError("runtime validation requires exactly five unique cases")
    return payload


def _create_ephemeral_test_session(client: httpx.Client) -> str:
    nonce = uuid4().hex
    username = f"p310_{nonce[:20]}"
    password = f"P3!{nonce}"
    registration = client.post(
        "/api/users",
        json={
            "username": username,
            "password": password,
            "email": f"{username}@example.invalid",
        },
    )
    registration.raise_for_status()
    login = client.post(
        "/api/auth/login",
        json={"username": username, "password": password},
    )
    login.raise_for_status()
    token = login.json()["data"]["token"]
    if not isinstance(token, str) or not token:
        raise RuntimeError("test login returned no token")
    return token


def _execute_case(
    *,
    client: httpx.Client,
    headers: dict[str, str],
    case: dict[str, Any],
    fixture_directory: Path,
    trace_path: Path,
    timeout_seconds: int,
) -> dict[str, Any]:
    fixture = fixture_directory / case["fixture"]
    started = monotonic()
    data: dict[str, Any] = {
        "skill": "commercial-legal.review",
        "skillId": case["skill_id"],
        "reviewMode": case["review_mode"],
    }
    if case["focus_dimensions"]:
        data["focusDimensions"] = case["focus_dimensions"]
    with fixture.open("rb") as file_handle:
        upload = client.post(
            "/api/documents/upload",
            headers=headers,
            data=data,
            files={"file": (fixture.name, file_handle, "application/pdf")},
        )
    upload.raise_for_status()
    upload_data = upload.json()["data"]
    document_id = int(upload_data["documentId"])
    vector_document_id = str(upload_data["vectorDocumentId"])
    task_id = int(upload_data["taskId"])
    print(
        f"{case['case_id']} submitted document_id={document_id} "
        f"task_id={task_id} attempt=1"
    )

    deadline = monotonic() + timeout_seconds
    task_data: dict[str, Any] | None = None
    while monotonic() < deadline:
        response = client.get(f"/api/tasks/{task_id}", headers=headers)
        response.raise_for_status()
        task_data = response.json()["data"]
        if task_data["status"] in {"SUCCESS", "FAILED"}:
            break
        sleep(2)
    if task_data is None or task_data["status"] not in {"SUCCESS", "FAILED"}:
        return {
            "case_id": case["case_id"],
            "attempt_count": 1,
            "status": "timeout",
            "error_category": "TIMEOUT",
            "document_id": document_id,
            "vector_document_id": vector_document_id,
            "task_id": task_id,
            "duration_seconds": round(monotonic() - started, 3),
        }

    trace = _wait_for_trace(trace_path, vector_document_id)
    if task_data["status"] != "SUCCESS":
        return {
            "case_id": case["case_id"],
            "attempt_count": 1,
            "status": "failed",
            "error_category": (
                trace.get("error_category", "UNKNOWN") if trace else "UNKNOWN"
            ),
            "run_id": trace.get("run_id") if trace else None,
            "failure_diagnostic": (
                trace.get("failure_diagnostic") if trace else None
            ),
            "llm_node_metrics": (
                trace.get("llm_node_metrics", []) if trace else []
            ),
            "document_id": document_id,
            "vector_document_id": vector_document_id,
            "task_id": task_id,
            "duration_seconds": round(monotonic() - started, 3),
        }

    result = json.loads(task_data["result"])
    analysis = result["analysis"]
    metadata = result["review_configuration"]
    if trace is None:
        raise RuntimeError("successful task has no validation trace")
    return _safe_success_result(
        case=case,
        document_id=document_id,
        vector_document_id=vector_document_id,
        task_id=task_id,
        duration_seconds=round(monotonic() - started, 3),
        analysis=analysis,
        metadata=metadata,
        trace=trace,
    )


def _wait_for_trace(path: Path, document_id: str) -> dict[str, Any] | None:
    deadline = monotonic() + 10
    while monotonic() < deadline:
        if path.exists():
            records = [
                json.loads(line)
                for line in path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            match = next(
                (item for item in reversed(records) if item["document_id"] == document_id),
                None,
            )
            if match is not None:
                return match
        sleep(0.2)
    return None


def _safe_success_result(
    *,
    case: dict[str, Any],
    document_id: int,
    vector_document_id: str,
    task_id: int,
    duration_seconds: float,
    analysis: dict[str, Any],
    metadata: dict[str, Any],
    trace: dict[str, Any],
) -> dict[str, Any]:
    issues = trace["issues"]
    reported_dimensions = _reported_dimensions(issues)
    expected_dimensions = set(case["expected_dimensions_present"])
    relevant_dimensions = sorted(expected_dimensions.intersection(reported_dimensions))
    skill_alignment = (
        len(relevant_dimensions) / len(reported_dimensions)
        if reported_dimensions
        else 0.0
    )
    expected_perspective = case["expected_perspective"]
    perspective_markers = sorted({
        marker
        for issue in issues
        for marker in issue["perspective_markers"].get(expected_perspective, [])
    })
    evidence_items = [item for issue in issues for item in issue["evidence"]]
    evidence_valid = bool(issues) and all(
        issue["evidence_ids"]
        and len(issue["evidence_ids"]) == len(issue["evidence"])
        and all(
            item["document_id"] == vector_document_id
            and isinstance(item["page"], int)
            and item["page"] > 0
            and isinstance(item["chunk_index"], int)
            and item["chunk_index"] >= 0
            for item in issue["evidence"]
        )
        for issue in issues
    )
    citations = [item for issue in issues for item in issue["legal_citations"]]
    citation_valid = all(
        item["law_name"]
        and item["article_number"]
        and item["version"]
        and isinstance(item["source_url"], str)
        and item["source_url"].startswith(("http://", "https://"))
        and isinstance(item["content_hash"], str)
        and re.fullmatch(r"[0-9a-f]{64}", item["content_hash"])
        for item in citations
    )
    unsupported_legal_claim_count = sum(
        _requires_legal_evidence(issue) and not issue["legal_citations"]
        for issue in issues
    )
    focus = set(case["focus_dimensions"])
    focused_scope_precision = (
        len(focus.intersection(reported_dimensions)) / len(reported_dimensions)
        if focus and reported_dimensions
        else None
    )
    expected_runtime_dimensions = (
        case["focus_dimensions"]
        if case["review_mode"] == "clause_focused"
        else trace["effective_review_dimensions"]
    )
    runtime_valid = (
        trace["status"] == "success"
        and trace["skill_id"] == case["skill_id"]
        and trace["skill_version"] == "v1.0"
        and trace["professional_policy_version"] == "1.0"
        and trace["review_mode"] == case["review_mode"]
        and trace["review_mode_version"] == "v1.0"
        and trace["perspective"] == expected_perspective
        and set(trace["effective_review_dimensions"]) == set(expected_runtime_dimensions)
        and metadata["skill_id"] == case["skill_id"]
        and metadata["review_mode"] == case["review_mode"]
    )
    return {
        "case_id": case["case_id"],
        "attempt_count": 1,
        "status": "success",
        "document_id": document_id,
        "vector_document_id": vector_document_id,
        "task_id": task_id,
        "run_id": trace["run_id"],
        "duration_seconds": duration_seconds,
        "runtime_metadata_valid": runtime_valid,
        "skill_id": trace["skill_id"],
        "skill_version": trace["skill_version"],
        "professional_policy_version": trace["professional_policy_version"],
        "review_mode": trace["review_mode"],
        "review_mode_version": trace["review_mode_version"],
        "perspective": trace["perspective"],
        "effective_review_dimensions": trace["effective_review_dimensions"],
        "verified_issue_count": trace["verified_issue_count"],
        "reported_dimensions": reported_dimensions,
        "relevant_dimensions": relevant_dimensions,
        "skill_alignment": round(skill_alignment, 4),
        "perspective_markers": perspective_markers,
        "focused_scope_precision": (
            round(focused_scope_precision, 4)
            if focused_scope_precision is not None
            else None
        ),
        "evidence_count": len(evidence_items),
        "evidence_valid": evidence_valid,
        "legal_citation_count": len(citations),
        "legal_citation_valid": citation_valid,
        "unsupported_legal_claim_count": unsupported_legal_claim_count,
        "output_fingerprint": trace["output_fingerprint"],
        "trace": trace["trace"],
        "llm_metrics": trace["metrics"],
        "llm_node_metrics": trace.get("llm_node_metrics", []),
        "public_report_issue_count": len(analysis.get("issues", [])),
    }


def _reported_dimensions(issues: list[dict[str, Any]]) -> list[str]:
    dimensions: set[str] = set()
    for issue in issues:
        category = issue.get("risk_category")
        if isinstance(category, str) and category.strip():
            normalized = category.strip().lower()
            if normalized.endswith("_risk"):
                normalized = normalized[:-5]
            dimensions.add(normalized)
            continue
        dimensions.update(issue.get("dimension_markers", []))
    return sorted(dimensions)


def _requires_legal_evidence(issue: dict[str, Any]) -> bool:
    structured = issue.get("requires_legal_evidence")
    if isinstance(structured, bool):
        return structured
    return bool(issue.get("asserts_legal_claim"))


def _build_report(
    manifest: dict[str, Any],
    results: list[dict[str, Any]],
    started_at: datetime,
) -> dict[str, Any]:
    successful = [item for item in results if item["status"] == "success"]
    party_a = next((item for item in results if item["case_id"].endswith("party-a")), None)
    party_b = next((item for item in results if item["case_id"].endswith("party-b")), None)
    perspective_alignment = bool(
        party_a
        and party_b
        and party_a["status"] == party_b["status"] == "success"
        and party_a["perspective_markers"]
        and party_b["perspective_markers"]
        and party_a["output_fingerprint"] != party_b["output_fingerprint"]
    )
    focused = next(
        (item for item in results if item["case_id"].endswith("clause-focused")),
        None,
    )
    metrics = {
        "scenario_success_rate": round(len(successful) / len(results), 4),
        "skill_alignment": round(
            sum(item["skill_alignment"] for item in successful) / len(successful),
            4,
        ) if successful else 0.0,
        "perspective_alignment": 1.0 if perspective_alignment else 0.0,
        "focused_scope_precision": (
            focused.get("focused_scope_precision") if focused else None
        ),
        "evidence_validity": round(
            sum(item["evidence_valid"] for item in successful) / len(successful),
            4,
        ) if successful else 0.0,
        "legal_citation_validity": round(
            sum(item["legal_citation_valid"] for item in successful) / len(successful),
            4,
        ) if successful else 0.0,
        "unsupported_legal_claim_count": sum(
            item["unsupported_legal_claim_count"] for item in successful
        ),
        "average_latency_seconds": round(
            sum(item["duration_seconds"] for item in results) / len(results), 3
        ),
    }
    return {
        "version": manifest["version"],
        "validation_type": "controlled_real_runtime_not_statistical_benchmark",
        "started_at": started_at.isoformat(),
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "scenario_count": len(results),
        "attempt_count": sum(item["attempt_count"] for item in results),
        "metrics": metrics,
        "scenarios": results,
    }


if __name__ == "__main__":
    main()
