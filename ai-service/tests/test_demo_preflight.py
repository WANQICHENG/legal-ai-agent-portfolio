from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from app.core.config import Settings
from scripts import demo_preflight


class FakeHttpResponse:
    status = 401

    def __enter__(self) -> FakeHttpResponse:
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self) -> bytes:
        return b'{"detail":"Unauthorized"}'


class FakeOpener:
    def open(self, request: object, timeout: float) -> FakeHttpResponse:
        return FakeHttpResponse()


class DemoPreflightTest(unittest.TestCase):
    def test_network_probe_uses_no_proxy_handler_in_direct_mode(self) -> None:
        with patch.object(
            demo_preflight,
            "build_opener",
            return_value=FakeOpener(),
        ) as opener_factory:
            probe = demo_preflight._http_probe(
                demo_preflight.DEEPSEEK_PROBE_URL,
                use_environment_proxy=False,
                timeout=10.0,
            )

        handler = opener_factory.call_args.args[0]
        self.assertEqual(handler.proxies, {})
        self.assertEqual(probe.status, 401)
        self.assertIsNone(probe.error_type)

    def test_primary_document_is_checked_with_read_only_sqlite(self) -> None:
        contract = demo_preflight.PRIMARY_DEMO_CONTRACT
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "chroma.sqlite3"
            connection = sqlite3.connect(database)
            connection.execute(
                "CREATE TABLE embedding_metadata "
                "(id INTEGER, key TEXT, string_value TEXT)"
            )
            connection.executemany(
                "INSERT INTO embedding_metadata VALUES (?, ?, ?)",
                [
                    (1, "document_id", contract.vector_document_id),
                    (1, "filename", contract.filename),
                    (2, "document_id", contract.vector_document_id),
                    (2, "filename", contract.filename),
                ],
            )
            connection.commit()
            connection.close()

            result = demo_preflight.check_chroma_document(contract, database)

        self.assertTrue(result.passed)
        self.assertIn("chunks=2", result.detail)

    @patch.object(demo_preflight.shutil, "which", return_value="/usr/bin/mysql")
    @patch.object(demo_preflight.subprocess, "run")
    def test_database_check_is_select_only_and_hides_password(
        self,
        run: Mock,
        which: Mock,
    ) -> None:
        del which
        contract = demo_preflight.PRIMARY_DEMO_CONTRACT
        expected_row = "\t".join(
            [
                str(contract.database_document_id),
                contract.filename,
                contract.vector_document_id,
                str(contract.task_id),
                "SUCCESS",
            ]
        )
        run.return_value = subprocess.CompletedProcess([], 0, expected_row, "")

        with tempfile.TemporaryDirectory() as directory:
            env_file = Path(directory) / ".env.local"
            env_file.write_text(
                "DB_URL=jdbc:mysql://127.0.0.1:3306/legal_ai\n"
                "DB_USERNAME=local_user\n"
                "DB_PASSWORD=SENSITIVE_DB_PASSWORD\n",
                encoding="utf-8",
            )
            result = demo_preflight.check_demo_database(contract, env_file)

        command = run.call_args.args[0]
        mysql_env = run.call_args.kwargs["env"]
        execute_arg = next(item for item in command if item.startswith("--execute="))
        query = execute_arg.removeprefix("--execute=").upper()
        self.assertTrue(result.passed)
        self.assertTrue(query.startswith("SELECT "))
        for forbidden in ("INSERT", "UPDATE", "DELETE", "CREATE", "ALTER", "DROP"):
            self.assertNotIn(forbidden, query)
        self.assertNotIn("SENSITIVE_DB_PASSWORD", " ".join(command))
        self.assertEqual(mysql_env["MYSQL_PWD"], "SENSITIVE_DB_PASSWORD")

    def test_demo_process_requires_runtime_flag_and_direct_proxy_isolation(self) -> None:
        process_env = {
            **os.environ,
            "AGENT_CORE_V2_ENABLED": "true",
            "DEMO_NETWORK_MODE": "DIRECT",
        }
        for name in (
            "HTTP_PROXY",
            "HTTPS_PROXY",
            "ALL_PROXY",
            "http_proxy",
            "https_proxy",
            "all_proxy",
        ):
            process_env.pop(name, None)

        with tempfile.TemporaryDirectory() as directory:
            pid_file = Path(directory) / "demo.pid"
            process = subprocess.Popen(
                [sys.executable, "-c", "import time; time.sleep(10)"],
                env=process_env,
            )
            try:
                pid_file.write_text(str(process.pid), encoding="utf-8")
                result = demo_preflight.check_demo_process(pid_file, "DIRECT")
            finally:
                process.terminate()
                process.wait(timeout=5)

        self.assertTrue(result.passed)
        self.assertIn("ENABLED", result.detail)
        self.assertIn("network=DIRECT", result.detail)

    def test_demo_script_scopes_flag_and_network_without_secrets(self) -> None:
        script = (
            demo_preflight.AI_SERVICE_DIR / "scripts" / "start_demo_ai.sh"
        ).read_text(encoding="utf-8")

        self.assertIn("export AGENT_CORE_V2_ENABLED=true", script)
        self.assertIn("export DEMO_NETWORK_MODE=DIRECT", script)
        self.assertIn("unset HTTP_PROXY HTTPS_PROXY ALL_PROXY", script)
        for forbidden in (
            "DEEPSEEK_API_KEY=",
            "DB_PASSWORD=",
            "JWT_SECRET=",
            "AI_SERVICE_TOKEN=",
        ):
            self.assertNotIn(forbidden, script)

    def test_production_feature_flag_default_remains_disabled(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(Settings(_env_file=None).agent_core_v2_enabled)

    def test_preflight_has_no_model_endpoint(self) -> None:
        self.assertEqual(
            demo_preflight.DEEPSEEK_PROBE_URL,
            "https://api.deepseek.com/",
        )
        self.assertNotIn("chat/completions", demo_preflight.DEEPSEEK_PROBE_URL)


if __name__ == "__main__":
    unittest.main()
