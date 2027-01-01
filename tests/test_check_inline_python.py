"""Tests for the inline-Python session check.

Shell recipes route multi-line Python through `run-py.sh`. A PATH shim would
also block the tools that use `python3 -c` internally, so the check is a
read-only report over one session's shell calls.
"""
import importlib.util
import io
import json
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

HUB = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "check_inline_python", HUB / "tools/bin/check-inline-python.py"
)
tool = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tool)


class MatcherTests(unittest.TestCase):
    def test_a_script_file_is_clean(self):
        self.assertEqual(tool.find_inline("python3 tools/bin/foo.py"), [])

    def test_c_flag_is_flagged(self):
        self.assertEqual(len(tool.find_inline("python3 -c 'print(1)'")), 1)

    def test_stdin_is_flagged(self):
        command = "cat x | python3 - <<'PY'\nprint(1)\nPY"
        self.assertEqual(len(tool.find_inline(command)), 1)

    def test_indented_c_flag_is_flagged(self):
        self.assertEqual(len(tool.find_inline("  python3 -c 'print(1)'")), 1)

    def test_absolute_python_is_flagged(self):
        self.assertEqual(
            len(tool.find_inline("/opt/homebrew/bin/python3 -c 'print(1)'")), 1
        )

    def test_python_minor_version_is_flagged(self):
        self.assertEqual(len(tool.find_inline("python3.11 -c 'print(1)'")), 1)

    def test_module_mode_is_clean(self):
        self.assertEqual(tool.find_inline("python3 -m json.tool file.json"), [])

    def test_run_py_is_clean(self):
        self.assertEqual(tool.find_inline("run-py.sh - <<'PY'\nprint(1)\nPY"), [])

    def test_three_lines_report_three_hits(self):
        command = "python3 -c 'a'\npython3 - <<'PY'\nb\nPY\npython3 script.py"
        self.assertEqual(len(tool.find_inline(command)), 2)

    def test_quoted_grep_patterns_are_clean(self):
        commands = [
            'grep -cE "python3 -|python3 -c" /tmp/file',
            "grep -E 'python3 -|python3 -c' /tmp/file",
            "grep -nE 'x; python3 -c' /tmp/file",
            "echo \"python3 -c 'print(1)'\"",
            "bash -c 'grep -cE \"python3 -|python3 -c\" /tmp/file'",
        ]
        for command in commands:
            with self.subTest(command=command):
                self.assertEqual(tool.find_inline(command), [])

    def test_piped_bare_stdin_is_flagged(self):
        self.assertEqual(len(tool.find_inline("cat x | python3 -")), 1)

    def test_shell_payloads_are_inspected(self):
        commands = [
            "bash -c \"python3 -c 'print(1)'\"",
            "bash -lc \"python3 -c 'print(1)'\"",
            "sh -c \"cat x | python3 -\"",
            "eval \"python3 -c 'print(1)'\"",
        ]
        for command in commands:
            with self.subTest(command=command):
                self.assertEqual(len(tool.find_inline(command)), 1)

    def test_attached_c_flag_is_flagged(self):
        self.assertEqual(len(tool.find_inline("python3 -c'print(1)'")), 1)

    def test_interpreter_flags_before_c_or_stdin_are_flagged(self):
        commands = [
            "python3 -u -c 'print(1)'",
            "python3 -W ignore -c 'print(1)'",
            "python3 -B - <<'PY'",
            "python3 <<'EOF'",
            "cat x | python3",
        ]
        for command in commands:
            with self.subTest(command=command):
                self.assertEqual(len(tool.find_inline(command)), 1)

    def test_run_py_mentions_do_not_hide_other_inline_python(self):
        commands = [
            "echo run-py.sh; python3 -c 'print(1)'",
            "python3 -c 'print(\"run-py.sh\")'",
            "python3 -c 'print(1)' # run-py.sh",
        ]
        for command in commands:
            with self.subTest(command=command):
                self.assertEqual(len(tool.find_inline(command)), 1)


class CliTests(unittest.TestCase):
    def test_cli_reports_a_hit(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "session.db"
            db = sqlite3.connect(path)
            db.execute("create table session_v2 (id text primary key, title text, time_created text)")
            db.execute("create table session_message (id text, session_id text, seq integer, type text)")
            db.execute("create table session_part (message_id text, ordinal integer, type text, data text)")
            db.execute("insert into session_v2 values ('ses_test', 'test', '2026-01-01')")
            db.execute("insert into session_message values ('m1', 'ses_test', 1, 'assistant')")
            part = {
                "name": "shell",
                "state": {"input": {"command": "python3 -c 'print(1)'"}},
            }
            db.execute(
                "insert into session_part values ('m1', 1, 'tool', ?)",
                (json.dumps(part),),
            )
            db.commit()
            db.close()

            output = io.StringIO()
            with redirect_stdout(output):
                code = tool.main(["--db", str(path), "--session", "ses_test"])

            self.assertEqual(code, 1)
            self.assertIn("1 inline python call", output.getvalue())

    def test_cli_is_clean_without_a_hit(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "session.db"
            db = sqlite3.connect(path)
            db.execute("create table session_v2 (id text primary key, title text, time_created text)")
            db.execute("create table session_message (id text, session_id text, seq integer, type text)")
            db.execute("create table session_part (message_id text, ordinal integer, type text, data text)")
            db.execute("insert into session_v2 values ('ses_test', 'test', '2026-01-01')")
            db.execute("insert into session_message values ('m1', 'ses_test', 1, 'assistant')")
            part = {
                "name": "shell",
                "state": {"input": {"command": "run-py.sh script.py"}},
            }
            db.execute(
                "insert into session_part values ('m1', 1, 'tool', ?)",
                (json.dumps(part),),
            )
            db.commit()
            db.close()

            output = io.StringIO()
            with redirect_stdout(output):
                code = tool.main(["--db", str(path), "--session", "ses_test"])

            self.assertEqual(code, 0)
            self.assertIn("0 inline python call", output.getvalue())

    def test_cli_checks_t3_thread(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "statev2.sqlite"
            db = sqlite3.connect(path)
            db.execute(
                "create table orchestration_v2_projection_threads "
                "(thread_id text primary key, title text, updated_at text, deleted_at text)"
            )
            db.execute(
                "create table orchestration_v2_projection_turn_items "
                "(thread_id text, ordinal integer, type text, payload_json text)"
            )
            db.execute(
                "insert into orchestration_v2_projection_threads values "
                "('thr_abc123', 'demo thread', '2026-12-22T00:00:00Z', null)"
            )
            db.execute(
                "insert into orchestration_v2_projection_turn_items values "
                "('thr_abc123', 1, 'command_execution', ?)",
                (json.dumps({"input": "python3 - <<'EOF'\nprint(1)\nEOF"}),),
            )
            db.execute(
                "insert into orchestration_v2_projection_turn_items values "
                "('thr_abc123', 2, 'command_execution', ?)",
                (json.dumps({"input": "cat <<'EOF' | tools/bin/run-py.sh\nprint(1)\nEOF"}),),
            )
            db.commit()
            db.close()

            listing = io.StringIO()
            with redirect_stdout(listing):
                list_code = tool.main(["--t3-db", str(path), "--t3-list"])
            self.assertEqual(list_code, 0)
            self.assertIn("thr_abc123", listing.getvalue())

            output = io.StringIO()
            with redirect_stdout(output):
                code = tool.main(["--t3-db", str(path), "--t3-thread", "thr_abc"])
            self.assertEqual(code, 1)
            self.assertIn("thread thr_abc123: 1 inline python call", output.getvalue())

    def test_usage_errors_exit_with_code_two(self):
        with self.assertRaises(SystemExit) as missing:
            tool.main(["--db", "/nonexistent/opencode.db", "--session", "ses_test"])
        self.assertEqual(missing.exception.code, 2)

        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "session.db"
            db = sqlite3.connect(path)
            db.execute("create table session_v2 (id text primary key, title text, time_created text)")
            db.commit()
            db.close()
            with self.assertRaises(SystemExit) as unknown:
                tool.main(["--db", str(path), "--session", "ses_missing"])
        self.assertEqual(unknown.exception.code, 2)

    def test_like_prefix_escapes_underscore_wildcard(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "session.db"
            db = sqlite3.connect(path)
            db.execute("create table session_v2 (id text primary key, title text, time_created text)")
            db.execute("create table session_message (id text, session_id text, seq integer, type text)")
            db.execute("create table session_part (message_id text, ordinal integer, type text, data text)")
            db.execute("insert into session_v2 values ('ses_1', 'target', '2026-01-02')")
            db.execute("insert into session_v2 values ('sesX1', 'decoy', '2026-01-01')")
            db.commit()
            db.close()

            output = io.StringIO()
            with redirect_stdout(output):
                code = tool.main(["--db", str(path), "--session", "ses_"])
            self.assertEqual(code, 0)
            self.assertIn("session ses_1", output.getvalue())

    def test_null_state_input_is_ignored(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "session.db"
            db = sqlite3.connect(path)
            db.execute("create table session_v2 (id text primary key, title text, time_created text)")
            db.execute("create table session_message (id text, session_id text, seq integer, type text)")
            db.execute("create table session_part (message_id text, ordinal integer, type text, data text)")
            db.execute("insert into session_v2 values ('ses_test', 'test', '2026-01-01')")
            db.execute("insert into session_message values ('m1', 'ses_test', 1, 'assistant')")
            db.execute(
                "insert into session_part values ('m1', 1, 'tool', ?)",
                (json.dumps({"name": "shell", "state": {"input": None}}),),
            )
            db.commit()
            db.close()

            output = io.StringIO()
            with redirect_stdout(output):
                code = tool.main(["--db", str(path), "--session", "ses_test"])
            self.assertEqual(code, 0)
            self.assertIn("0 inline python call", output.getvalue())


if __name__ == "__main__":
    unittest.main()
