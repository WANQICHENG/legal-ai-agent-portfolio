"""Mechanical demo readiness checks that never invoke model inference."""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener

from dotenv import dotenv_values

PROJECT_ROOT = Path(__file__).resolve().parents[2]
AI_SERVICE_DIR = PROJECT_ROOT / "ai-service"
EXPECTED_BRANCH = "feat/agent-mvp-v1"
DEEPSEEK_PROBE_URL = "https://api.deepseek.com/"


@dataclass(frozen=True)
class DemoContract:
    database_document_id: int
    task_id: int
    filename: str
    vector_document_id: str


PRIMARY_DEMO_CONTRACT = DemoContract(
    database_document_id=18,
    task_id=18,
    filename="citation_v1_gold_contract.pdf",
    vector_document_id="a48e95df-8db3-458c-a2eb-87b6458f0801",
)

BACKUP_DEMO_CONTRACT = DemoContract(
    database_document_id=19,
    task_id=19,
    filename="AI法律Agent测试合同_企业软件服务合同.pdf",
    vector_document_id="1d19e21d-fd8f-40f3-b534-6f22f05dd091",
)


@dataclass(frozen=True)
class CheckResult:
    label: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class HttpProbe:
    status: int | None
    duration_seconds: float
    body: bytes
    error_type: str | None = None


def _http_probe(url: str, *, use_environment_proxy: bool, timeout: float) -> HttpProbe:
    opener = build_opener() if use_environment_proxy else build_opener(ProxyHandler({}))
    request = Request(url, method="GET", headers={"User-Agent": "legal-ai-demo-preflight/1"})
    started_at = time.perf_counter()
    try:
        with opener.open(request, timeout=timeout) as response:
            body = response.read()
            return HttpProbe(
                status=response.status,
                duration_seconds=time.perf_counter() - started_at,
                body=body,
            )
    except HTTPError as exc:
        return HttpProbe(
            status=exc.code,
            duration_seconds=time.perf_counter() - started_at,
            body=exc.read(),
        )
    except Exception as exc:  # noqa: BLE001 - safe type-only diagnostics
        return HttpProbe(
            status=None,
            duration_seconds=time.perf_counter() - started_at,
            body=b"",
            error_type=type(exc).__name__,
        )


def check_git(*, require_clean: bool) -> CheckResult:
    branch = _git("branch", "--show-current")
    status = _git("status", "--short")
    if branch != EXPECTED_BRANCH:
        return CheckResult("Git", False, f"unexpected branch: {branch or 'unknown'}")
    if status and require_clean:
        return CheckResult("Git", False, "working tree is not clean")
    detail = f"branch={branch}"
    if status:
        detail += f", review_changes={len(status.splitlines())}"
    else:
        detail += ", clean"
    return CheckResult("Git", True, detail)


def _git(*args: str) -> str:
    completed = subprocess.run(
        ["git", "-C", str(PROJECT_ROOT), *args],
        check=False,
        capture_output=True,
        text=True,
        timeout=5,
    )
    return completed.stdout.strip() if completed.returncode == 0 else ""


def check_ai_health(url: str) -> CheckResult:
    probe = _http_probe(url, use_environment_proxy=False, timeout=3.0)
    if probe.status != 200:
        return _http_failure("AI Service", probe)
    try:
        payload = json.loads(probe.body)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return CheckResult("AI Service", False, "health response is not JSON")
    if payload != {"status": "AI Service Running"}:
        return CheckResult("AI Service", False, "unexpected health response")
    return CheckResult("AI Service", True, f"{probe.duration_seconds:.3f}s")


def check_http_service(label: str, url: str, accepted_statuses: set[int]) -> CheckResult:
    probe = _http_probe(url, use_environment_proxy=False, timeout=3.0)
    if probe.status not in accepted_statuses:
        return _http_failure(label, probe)
    return CheckResult(
        label,
        True,
        f"HTTP {probe.status}, {probe.duration_seconds:.3f}s",
    )


def check_deepseek_route(mode: str) -> CheckResult:
    normalized_mode = mode.strip().upper()
    if normalized_mode not in {"DIRECT", "PROXY"}:
        return CheckResult("DeepSeek route", False, "mode must be DIRECT or PROXY")
    probe = _http_probe(
        DEEPSEEK_PROBE_URL,
        use_environment_proxy=normalized_mode == "PROXY",
        timeout=10.0,
    )
    if probe.status not in {200, 401, 403, 404}:
        return _http_failure("DeepSeek route", probe)
    return CheckResult(
        "DeepSeek route",
        True,
        f"{normalized_mode}, HTTP {probe.status}, {probe.duration_seconds:.3f}s",
    )


def _http_failure(label: str, probe: HttpProbe) -> CheckResult:
    if probe.status is not None:
        detail = f"unexpected HTTP {probe.status}"
    else:
        detail = f"transport failure: {probe.error_type or 'unknown'}"
    return CheckResult(label, False, detail)


def check_demo_process(pid_file: Path, expected_mode: str) -> CheckResult:
    try:
        pid = int(pid_file.read_text(encoding="utf-8").strip())
        environ_bytes = Path(f"/proc/{pid}/environ").read_bytes()
    except (FileNotFoundError, PermissionError, ValueError, ProcessLookupError):
        return CheckResult("Agent Core v2", False, "demo AI process not found")

    selected_names = {
        "AGENT_CORE_V2_ENABLED",
        "DEMO_NETWORK_MODE",
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy",
    }
    selected: dict[str, str] = {}
    for item in environ_bytes.split(b"\0"):
        key, separator, value = item.partition(b"=")
        if not separator:
            continue
        decoded_key = key.decode("utf-8", errors="ignore")
        if decoded_key in selected_names:
            selected[decoded_key] = value.decode("utf-8", errors="ignore")

    if selected.get("AGENT_CORE_V2_ENABLED", "").lower() != "true":
        return CheckResult("Agent Core v2", False, "runtime flag is not enabled")
    runtime_mode = selected.get("DEMO_NETWORK_MODE", "").upper()
    if runtime_mode != expected_mode.upper():
        return CheckResult("Agent Core v2", False, "runtime network mode mismatch")
    proxy_names = {
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy",
    }
    if runtime_mode == "DIRECT" and any(selected.get(name) for name in proxy_names):
        return CheckResult("Agent Core v2", False, "proxy variables remain in DIRECT mode")
    if runtime_mode == "PROXY" and not any(selected.get(name) for name in proxy_names):
        return CheckResult("Agent Core v2", False, "proxy variables missing in PROXY mode")
    return CheckResult("Agent Core v2", True, f"ENABLED, network={runtime_mode}")


def check_chroma_document(contract: DemoContract, database_path: Path) -> CheckResult:
    if not database_path.is_file():
        return CheckResult("Demo document", False, "Chroma database not found")
    uri = f"file:{database_path}?mode=ro&immutable=1"
    try:
        connection = sqlite3.connect(uri, uri=True)
        row = connection.execute(
            """
            SELECT COUNT(DISTINCT document_metadata.id), MAX(filename_metadata.string_value)
            FROM embedding_metadata AS document_metadata
            LEFT JOIN embedding_metadata AS filename_metadata
              ON filename_metadata.id = document_metadata.id
             AND filename_metadata.key = 'filename'
            WHERE document_metadata.key = 'document_id'
              AND document_metadata.string_value = ?
            """,
            (contract.vector_document_id,),
        ).fetchone()
        connection.close()
    except sqlite3.Error:
        return CheckResult("Demo document", False, "Chroma read failed")
    chunk_count, filename = row or (0, None)
    if int(chunk_count or 0) < 1 or filename != contract.filename:
        return CheckResult("Demo document", False, "expected vector document is unavailable")
    return CheckResult("Demo document", True, f"{contract.filename}, chunks={chunk_count}")


def check_demo_database(contract: DemoContract, env_file: Path) -> CheckResult:
    if shutil.which("mysql") is None:
        return CheckResult("Demo task", False, "mysql client is unavailable")
    values = dotenv_values(env_file)
    db_url = str(values.get("DB_URL") or "")
    username = str(values.get("DB_USERNAME") or "")
    password = str(values.get("DB_PASSWORD") or "")
    if db_url.startswith("jdbc:"):
        db_url = db_url.removeprefix("jdbc:")
    parsed = urlsplit(db_url)
    database = parsed.path.lstrip("/")
    if not parsed.hostname or not database or not username or not password:
        return CheckResult("Demo task", False, "local database configuration is incomplete")

    query = (
        "SELECT d.id, d.filename, d.document_id, t.id, t.status "
        "FROM documents d JOIN analysis_tasks t ON t.document_id = d.id "
        f"WHERE d.id = {contract.database_document_id} "
        f"AND t.id = {contract.task_id} LIMIT 1"
    )
    command = [
        "mysql",
        "--protocol=TCP",
        f"--host={parsed.hostname}",
        f"--port={parsed.port or 3306}",
        f"--user={username}",
        f"--database={database}",
        "--batch",
        "--skip-column-names",
        f"--execute={query}",
    ]
    database_env = {**os.environ, "MYSQL_PWD": password}
    try:
        completed = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
            timeout=5,
            env=database_env,
        )
    except (OSError, subprocess.TimeoutExpired):
        return CheckResult("Demo task", False, "read-only database check failed")
    if completed.returncode != 0:
        return CheckResult("Demo task", False, "read-only database check failed")

    fields = completed.stdout.strip().split("\t")
    expected = [
        str(contract.database_document_id),
        contract.filename,
        contract.vector_document_id,
        str(contract.task_id),
        "SUCCESS",
    ]
    if fields != expected:
        return CheckResult("Demo task", False, "expected document/task pair is unavailable")
    return CheckResult("Demo task", True, f"task={contract.task_id}, status=SUCCESS")


def _chroma_database_path() -> Path:
    configured = os.environ.get("DEMO_CHROMA_DB")
    if configured:
        return Path(configured).expanduser()
    candidates = (
        AI_SERVICE_DIR / "chroma.sqlite3",
        AI_SERVICE_DIR / "data" / "chroma" / "chroma.sqlite3",
    )
    return next((candidate for candidate in candidates if candidate.is_file()), candidates[0])


def run_preflight() -> list[CheckResult]:
    mode = os.environ.get("DEMO_NETWORK_MODE", "DIRECT").upper()
    require_clean = os.environ.get("DEMO_PREFLIGHT_REQUIRE_CLEAN", "true").lower() == "true"
    pid_file = Path(
        os.environ.get("DEMO_AI_PID_FILE", "/tmp/legal-ai-agent-demo-ai.pid")
    )
    backend_url = os.environ.get("DEMO_BACKEND_URL", "http://127.0.0.1:8080")
    frontend_url = os.environ.get("DEMO_FRONTEND_URL", "http://127.0.0.1:5173")
    ai_url = os.environ.get("DEMO_AI_URL", "http://127.0.0.1:8000")
    backend_env_file = Path(
        os.environ.get("DEMO_BACKEND_ENV_FILE", str(PROJECT_ROOT / "backend" / ".env.local"))
    )
    return [
        check_git(require_clean=require_clean),
        check_ai_health(f"{ai_url.rstrip('/')}/health"),
        check_http_service(
            "Backend",
            f"{backend_url.rstrip('/')}/api/test",
            {200, 401},
        ),
        check_http_service("Frontend", f"{frontend_url.rstrip('/')}/", {200}),
        check_demo_process(pid_file, mode),
        check_deepseek_route(mode),
        check_chroma_document(PRIMARY_DEMO_CONTRACT, _chroma_database_path()),
        check_demo_database(PRIMARY_DEMO_CONTRACT, backend_env_file),
    ]


def main() -> int:
    results = run_preflight()
    print("DEMO PREFLIGHT\n")
    for result in results:
        status = "PASS" if result.passed else "FAIL"
        print(f"{result.label:<20} {status:<4} {result.detail}")
    if all(result.passed for result in results):
        print("\nREADY FOR DEMO")
        return 0
    print("\nNOT READY FOR DEMO")
    return 1


if __name__ == "__main__":
    sys.exit(main())
