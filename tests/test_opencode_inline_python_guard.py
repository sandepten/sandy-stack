"""Tests for the OpenCode inline-Python guard plugin.

The guard refuses shell calls that pass Python source inline, before they run,
and names the run-py.sh replacement instead.
"""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

HUB = Path(__file__).resolve().parents[1]
HARNESS = HUB / "tests/fixtures/inline_python_guard_harness.mjs"


def find_runner():
    node = shutil.which("node")
    if node:
        result = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=60)
        match = re.match(r"v(\d+)\.(\d+)", result.stdout.strip())
        if match and (int(match.group(1)), int(match.group(2))) >= (22, 6):
            return [node, "--experimental-strip-types", str(HARNESS)]
    bun = shutil.which("bun")
    if bun:
        return [bun, str(HARNESS)]
    return None


RUNNER = find_runner()


@unittest.skipUnless(
    RUNNER,
    "Node >= 22.6 or bun is required to load the TypeScript plugin",
)
class InlinePythonGuardPluginTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        result = subprocess.run(RUNNER, capture_output=True, text=True, cwd=HUB, timeout=60)
        if result.returncode != 0:
            raise AssertionError(
                f"harness failed with {result.returncode}:\n{result.stderr}\n{result.stdout}"
            )
        payload = json.loads(result.stdout)
        cls.exports = payload["exports"]
        cls.verdicts = {case["name"]: case for case in payload["cases"]}

    def verdict(self, name):
        self.assertIn(name, self.verdicts, f"harness did not report {name}")
        return self.verdicts[name]

    def assert_blocked(self, name):
        case = self.verdict(name)
        self.assertTrue(case["blocked"], case)
        return case

    def assert_allowed(self, name):
        case = self.verdict(name)
        self.assertFalse(case["blocked"], case)

    def test_c_flag_is_blocked(self):
        for name in (
            "python_c",
            "absolute_python_c",
            "minor_version_c",
            "indented_python_c",
            "separator_python_c",
            "attached_c_flag",
            "newline_separator_python_c",
            "bash_tool_python_c",
            "bash_c_python_c",
            "bash_lc_python_c",
            "eval_python_c",
        ):
            with self.subTest(name=name):
                case = self.assert_blocked(name)
                self.assertIn("run-py.sh", case["message"])

    def test_stdin_invocation_is_blocked(self):
        for name in ("python_stdin", "piped_python_stdin", "piped_bare_stdin"):
            with self.subTest(name=name):
                case = self.assert_blocked(name)
                self.assertIn("run-py.sh", case["message"])

    def test_script_file_is_allowed(self):
        self.assert_allowed("script_file")

    def test_module_mode_is_allowed(self):
        self.assert_allowed("module_mode")

    def test_run_py_is_allowed(self):
        self.assert_allowed("run_py_stdin")

    def test_quoted_text_not_at_command_position_is_allowed(self):
        for name in (
            "echo_text",
            "quoted_grep_pattern",
            "single_quoted_grep_pattern",
            "quoted_pattern_with_separator",
            "double_quoted_echo_inline",
            "shell_c_quoted_grep",
        ):
            with self.subTest(name=name):
                self.assert_allowed(name)

    def test_unknown_tool_fails_open(self):
        self.assert_allowed("unknown_tool")

    def test_missing_input_fails_open(self):
        self.assert_allowed("missing_input")
        self.assert_allowed("missing_command")

    def test_helpers_are_named_exports(self):
        self.assertEqual(self.exports["hasInlinePython"], "function")
        self.assertEqual(self.exports["defaultSetup"], "function")


if __name__ == "__main__":
    unittest.main()
