"""Tests for the shell-recipes pointer and the piped-Python anti-pattern.

A heredoc attached to `python3` supplies Python source on stdin, so a
command that also pipes data into that same stdin loses the data (ShellCheck
SC2259). The recipe in docs/agents/shell-recipes.md exists for this shape;
these tests keep the pointer wording sharp enough to be reached and keep the
anti-pattern out of the shipped shell snippets. A plain heredoc with no pipe
into Python is valid and stays allowed.
"""
import re
import unittest
from pathlib import Path

HUB = Path(__file__).resolve().parents[1]
AGENTS = HUB / "policy/AGENTS.md"
RECIPES = HUB / "docs/agents/shell-recipes.md"
PIPED_PYTHON_HEREDOC = re.compile(r"\|\s*python3?\s+-\s*<<")


def shell_recipe_pointer_line():
    for line in AGENTS.read_text(encoding="utf-8").splitlines():
        if "docs/agents/shell-recipes.md" in line:
            return line
    return ""


class PointerTests(unittest.TestCase):
    def test_pointer_names_each_trigger_branch(self):
        line = shell_recipe_pointer_line()
        self.assertTrue(line, "policy/AGENTS.md has no shell-recipes pointer")
        for trigger in ("piped Python", "run-py.sh", "heredoc", "SC2259", "exit code", "agent prompt"):
            self.assertIn(trigger, line)


class AntiPatternTests(unittest.TestCase):
    def offenders(self):
        hits = []
        roots = [HUB / "tools/bin", HUB / "docs/agents"]
        for root in roots:
            for path in sorted(root.rglob("*")):
                if not path.is_file() or path.is_symlink():
                    continue
                try:
                    text = path.read_text(encoding="utf-8")
                except (UnicodeDecodeError, OSError):
                    continue
                for number, line in enumerate(text.splitlines(), start=1):
                    if PIPED_PYTHON_HEREDOC.search(line):
                        hits.append(f"{path.relative_to(HUB)}:{number}: {line.strip()}")
        return hits

    def test_no_piped_python_heredoc_in_shell_snippets(self):
        self.assertEqual(self.offenders(), [])

    def test_recipe_keeps_the_temp_filter_shape(self):
        self.assertIn('tools/bin/run-py.sh "$filter"', RECIPES.read_text(encoding="utf-8"))
        self.assertNotIn("python3 -c", RECIPES.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
