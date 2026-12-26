import importlib.util
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from importlib.machinery import SourceFileLoader
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "tools" / "bin" / "session-log.py"


class SessionLogT3Tests(unittest.TestCase):
    def make_db(self, root: Path) -> Path:
        db = root / "statev2.sqlite"
        connection = sqlite3.connect(db)
        connection.executescript(
            """
            create table orchestration_v2_projection_threads (
                thread_id text primary key,
                title text,
                updated_at text,
                deleted_at text
            );
            create table orchestration_v2_projection_turn_items (
                turn_item_id text,
                thread_id text,
                ordinal integer,
                type text,
                status text,
                payload_json text
            );
            """
        )
        connection.execute(
            "insert into orchestration_v2_projection_threads values (?, ?, ?, null)",
            ("thread-abc", "Retro thread", "2026-12-12T15:00:00Z"),
        )
        connection.execute(
            "insert into orchestration_v2_projection_turn_items values (?, ?, ?, ?, ?, ?)",
            (
                "item-1",
                "thread-abc",
                1,
                "command_execution",
                "completed",
                json.dumps(
                    {
                        "input": "rg.sh --repo module-map",
                        "output": "found it",
                    }
                ),
            ),
        )
        connection.execute(
            "insert into orchestration_v2_projection_turn_items values (?, ?, ?, ?, ?, ?)",
            (
                "item-2",
                "thread-abc",
                2,
                "dynamic_tool",
                "completed",
                json.dumps(
                    {
                        "toolName": "execute",
                        "input": {"code": "return 1"},
                        "output": "1",
                    }
                ),
            ),
        )
        connection.commit()
        connection.close()
        return db

    def run_log(self, db: Path, *extra: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--t3-db", str(db), *extra],
            capture_output=True,
            text=True,
            timeout=30,
        )

    def test_t3_thread_prints_tool_calls(self):
        with tempfile.TemporaryDirectory() as temporary:
            db = self.make_db(Path(temporary))
            result = self.run_log(db, "--t3-thread", "thread-abc", "--tools-only")
            self.assertEqual(0, result.returncode, result.stdout + result.stderr)
            self.assertIn("thread thread-abc  Retro thread", result.stdout)
            self.assertIn("shell", result.stdout)
            self.assertIn("rg.sh --repo module-map", result.stdout)
            self.assertIn("execute", result.stdout)

    def test_t3_list_prints_recent_threads(self):
        with tempfile.TemporaryDirectory() as temporary:
            db = self.make_db(Path(temporary))
            result = self.run_log(db, "--t3-list")
            self.assertEqual(0, result.returncode, result.stdout + result.stderr)
            self.assertIn("thread-abc", result.stdout)
            self.assertIn("Retro thread", result.stdout)

    def test_unknown_t3_thread_fails_cleanly(self):
        with tempfile.TemporaryDirectory() as temporary:
            db = self.make_db(Path(temporary))
            result = self.run_log(db, "--t3-thread", "missing")
            self.assertNotEqual(0, result.returncode)
            self.assertIn("no T3 thread matches", result.stderr)
            self.assertNotIn("Traceback", result.stderr)


class ConnectTimeoutTests(unittest.TestCase):
    def test_connect_passes_an_explicit_sqlite_timeout(self):
        loader = SourceFileLoader("session_log_tool", str(SCRIPT))
        spec = importlib.util.spec_from_loader("session_log_tool", loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        sentinel = object()
        captured = {}

        def fake_connect(*args, **kwargs):
            captured["kwargs"] = kwargs
            return sentinel

        with tempfile.TemporaryDirectory() as temporary:
            db = Path(temporary) / "state.sqlite"
            db.write_text("", encoding="utf-8")
            with mock.patch.object(module.sqlite3, "connect", fake_connect):
                self.assertIs(module.connect(db), sentinel)
        self.assertEqual(captured["kwargs"].get("timeout"), 5.0)


if __name__ == "__main__":
    unittest.main()
