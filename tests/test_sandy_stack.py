"""Tests for bin/sandy-stack base + overlay composition and idempotent sync."""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

HUB_ROOT = Path(__file__).resolve().parent.parent
CLI_PATH = HUB_ROOT / "bin" / "sandy-stack"

_loader = importlib.machinery.SourceFileLoader("sandy_stack_cli", str(CLI_PATH))
_spec = importlib.util.spec_from_loader("sandy_stack_cli", _loader)
assert _spec and _spec.loader
hub_cli = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hub_cli)


def make_base(root: Path) -> Path:
    (root / "policy").mkdir(parents=True)
    (root / "rules").mkdir()
    (root / "agents").mkdir()
    (root / "skills" / "demo-skill").mkdir(parents=True)
    (root / "docs").mkdir()
    (root / "tools" / "bin").mkdir(parents=True)
    (root / "tools" / "opencode" / "base-guard").mkdir(parents=True)

    (root / "hub.toml").write_text(
        'schema = "sandy-stack.manifest.v1"\n'
        'id = "test-base"\n'
        'adapter_config = "adapters.toml"\n'
        'forbidden_terms = ["secretcorp"]\n'
        'forbidden_scan_exclude = ["hub.toml"]\n',
        encoding="utf-8",
    )
    (root / "adapters.toml").write_text(
        'schema = "sandy-stack.adapters.v1"\n'
        '[release]\nroot = "releases"\ncurrent = "releases/current"\n'
        '[policy]\nshared_target = "{home}/AGENTS.md"\n'
        '[skills]\nroot = "{home}/.agents/skills"\n'
        '[harnesses.opencode]\n'
        'root = "{home}/.config/opencode"\n'
        'skills_target = "{home}/.config/opencode/skills"\n'
        'policy_format = "none"\n'
        'rules_target = ""\n'
        'agents_target = "{home}/.config/opencode/agents"\n'
        'plugins_target = "{home}/.config/opencode/plugins"\n'
        '[harnesses.claude]\n'
        'root = "{home}/.claude"\n'
        'skills_target = ""\n'
        'policy_format = "generated-pointer"\n'
        'policy_target = "{home}/.claude/CLAUDE.md"\n'
        'rules_target = "{home}/.claude/rules"\n'
        'agents_target = ""\n'.replace("{home}", str(root / "_home")),
        encoding="utf-8",
    )
    (root / "policy" / "AGENTS.md").write_text("# Base\n\nKeep code small.\n", encoding="utf-8")
    (root / "policy" / "coverage.toml").write_text(
        'schema = "sandy-stack.rule-coverage.v1"\n'
        '[rules."keep-small"]\nanchor = "Keep code small."\n',
        encoding="utf-8",
    )
    (root / "rules" / "keep-small.mdc").write_text("---\ndescription: Small code\n---\nKeep it small.\n", encoding="utf-8")
    (root / "agents" / "helper.md").write_text("---\nname: helper\ndescription: Helper agent\n---\n", encoding="utf-8")
    (root / "skills" / "demo-skill" / "SKILL.md").write_text(
        "---\nname: demo-skill\ndescription: A valid demo skill for testing base composition.\n---\nBody\n",
        encoding="utf-8",
    )
    (root / "tools" / "bin" / "base-tool.sh").write_text("#!/bin/sh\necho base\n", encoding="utf-8")
    (root / "tools" / "opencode" / "base-guard" / "index.ts").write_text("export default { id: 'base' };\n", encoding="utf-8")
    entries = hub_cli.collect_skills(root)
    (root / "docs" / "SKILLS.md").write_text(hub_cli.render_skill_index(entries), encoding="utf-8")
    return root


def make_overlay(root: Path, ov_id: str = "work", overrides: list[str] | None = None, duplicate_rule: bool = False) -> Path:
    (root / "policy").mkdir(parents=True)
    (root / "rules").mkdir()
    (root / "skills" / "work-skill").mkdir(parents=True)
    (root / "tools" / "bin").mkdir(parents=True)
    (root / "tools" / "opencode" / "work-guard").mkdir(parents=True)
    (root / "repos").mkdir()

    ov_list = json.dumps(overrides or [])
    (root / "overlay.toml").write_text(
        f'schema = "sandy-stack.overlay.v1"\n'
        f'id = "{ov_id}"\n'
        f'policy = "policy/AGENTS.md"\n'
        f'rules_dir = "rules"\n'
        f'skills_dir = "skills"\n'
        f'tools_dir = "tools"\n'
        f'plugins_dir = "tools/opencode"\n'
        f'extra_dirs = ["repos"]\n'
        f'overrides = {ov_list}\n',
        encoding="utf-8",
    )
    (root / "policy" / "AGENTS.md").write_text("# Work overlay\n\nFollow work rules.\n", encoding="utf-8")
    rule_name = "keep-small.mdc" if duplicate_rule else "work-rule.mdc"
    (root / "rules" / rule_name).write_text("---\ndescription: Work rule\n---\nWork.\n", encoding="utf-8")
    (root / "skills" / "work-skill" / "SKILL.md").write_text(
        "---\nname: work-skill\ndescription: A valid work overlay skill for testing composition.\n---\nWork body\n",
        encoding="utf-8",
    )
    (root / "tools" / "bin" / "work-tool.sh").write_text("#!/bin/sh\necho work\n", encoding="utf-8")
    (root / "tools" / "opencode" / "work-guard" / "index.ts").write_text("export default { id: 'work' };\n", encoding="utf-8")
    (root / "repos" / "service.md").write_text("# Service\n", encoding="utf-8")
    return root


class SandyStackTest(unittest.TestCase):
    def test_verify_catches_forbidden_term(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = make_base(Path(td) / "base")
            hub = hub_cli.load_hub_manifest(base)
            self.assertEqual(hub_cli.verify_base(hub), [])
            (base / "docs" / "leak.md").write_text("Mention SecretCorp here.\n", encoding="utf-8")
            findings = hub_cli.verify_base(hub)
            self.assertTrue(any("secretcorp" in f for f in findings), findings)

    def test_find_stale_hook_execs(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td) / "ws"
            expected = Path(td) / "state" / "releases" / "current" / "tools" / "bin"

            good_hooks = ws / "good-repo" / ".git" / "hooks"
            good_hooks.mkdir(parents=True)
            (good_hooks / "pre-push").write_text(
                f"#!/bin/sh\n# pre-push-hook: managed by old/tools/bin/pre-push-hook.sh\nexec '{expected}/pre-push-hook.sh' hook\n",
                encoding="utf-8",
            )
            (good_hooks / "pre-push.sample").write_text(
                "#!/bin/sh\nexec /old/hub/tools/bin/pre-push-hook.sh hook\n",
                encoding="utf-8",
            )

            stale_hooks = ws / "stale-repo" / ".git" / "hooks"
            stale_hooks.mkdir(parents=True)
            (stale_hooks / "pre-push").write_text(
                "#!/bin/sh\nexec /old/hub/tools/bin/ui-check-hook.py hook\n",
                encoding="utf-8",
            )

            custom_hooks = ws / "custom-repo" / ".git" / "hooks"
            custom_hooks.mkdir(parents=True)
            (custom_hooks / "pre-push").write_text(
                "#!/bin/sh\nexec /usr/local/bin/custom-hook\n",
                encoding="utf-8",
            )

            warnings = hub_cli.find_stale_hook_execs(ws, expected)
            self.assertEqual(len(warnings), 1, warnings)
            self.assertIn("stale-repo/.git/hooks/pre-push:2", warnings[0])
            self.assertIn("/old/hub/tools/bin/ui-check-hook.py", warnings[0])

    def test_deterministic_compose_and_conflict_rules(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            base = make_base(t / "base")
            ov = make_overlay(t / "ov")
            hub = hub_cli.load_hub_manifest(base)
            overlay = hub_cli.load_overlay(ov)

            m1 = hub_cli.compose_release(hub, (overlay,), t / "out1")
            m2 = hub_cli.compose_release(hub, (overlay,), t / "out2")
            self.assertEqual(m1["digest"], m2["digest"])
            self.assertEqual(m1["counts"], {"skills": 2, "rules": 2, "agents": 1, "plugins": 2})

            policy = (t / "out1" / "policy" / "AGENTS.md").read_text(encoding="utf-8")
            self.assertIn("Keep code small.", policy)
            self.assertIn("<!-- overlay:work -->", policy)
            self.assertIn("Follow work rules.", policy)
            self.assertTrue((t / "out1" / "tools" / "bin" / "base-tool.sh").is_file())
            self.assertTrue((t / "out1" / "tools" / "bin" / "work-tool.sh").is_file())
            self.assertTrue((t / "out1" / "repos" / "service.md").is_file())

            ov_bad = make_overlay(t / "ov-bad", ov_id="bad", duplicate_rule=True)
            with self.assertRaises(hub_cli.HubError):
                hub_cli.compose_release(hub, (hub_cli.load_overlay(ov_bad),), t / "out-bad")

            ov_ok = make_overlay(t / "ov-ok", ov_id="ok", overrides=["rules/keep-small.mdc"], duplicate_rule=True)
            m3 = hub_cli.compose_release(hub, (hub_cli.load_overlay(ov_ok),), t / "out-ok")
            self.assertEqual(m3["provenance"]["rules/keep-small.mdc"], "overlay:ok")

    def test_sync_idempotent_and_adopt_backup(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            base = make_base(t / "base")
            ov = make_overlay(t / "ov")
            home = base / "_home"
            state = t / "state"
            skills_dir = home / ".agents" / "skills"
            skills_dir.mkdir(parents=True)
            (skills_dir / "local-only").mkdir()
            (skills_dir / "local-only" / "SKILL.md").write_text("local", encoding="utf-8")
            (home / "AGENTS.md").write_text("old policy", encoding="utf-8")

            profile = t / "profile.toml"
            profile.write_text(
                f'schema = "sandy-stack.profile.v1"\n'
                f'id = "test-machine"\n'
                f'state_root = "{state}"\n'
                f'overlays = ["{ov}"]\n'
                f'enabled_harnesses = ["opencode", "claude"]\n',
                encoding="utf-8",
            )

            rc = hub_cli.main(["--repo", str(base), "sync", "--profile", str(profile), "--apply"])
            self.assertEqual(rc, 2)
            self.assertEqual((home / "AGENTS.md").read_text(encoding="utf-8"), "old policy")
            self.assertTrue((skills_dir / "local-only" / "SKILL.md").is_file())

            rc = hub_cli.main(["--repo", str(base), "sync", "--profile", str(profile), "--apply", "--adopt"])
            self.assertEqual(rc, 0)
            self.assertTrue((home / "AGENTS.md").is_symlink())
            self.assertIn("Follow work rules.", (home / "AGENTS.md").read_text(encoding="utf-8"))
            self.assertTrue((home / ".claude" / "CLAUDE.md").is_file())
            self.assertTrue((home / ".config" / "opencode" / "plugins" / "work-guard").is_symlink())
            self.assertTrue((skills_dir / "local-only" / "SKILL.md").is_file())
            backups = list((state / "backups").rglob("*AGENTS.md"))
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].read_text(encoding="utf-8"), "old policy")

            rc = hub_cli.main(["--repo", str(base), "sync", "--profile", str(profile), "--check"])
            self.assertEqual(rc, 0)

            profile.write_text(
                f'schema = "sandy-stack.profile.v1"\n'
                f'id = "test-machine"\n'
                f'state_root = "{state}"\n'
                f'overlays = []\n'
                f'enabled_harnesses = ["opencode", "claude"]\n',
                encoding="utf-8",
            )
            rc = hub_cli.main(["--repo", str(base), "sync", "--profile", str(profile), "--apply"])
            self.assertEqual(rc, 0)
            self.assertFalse((skills_dir / "work-skill").exists())
            self.assertFalse((home / ".config" / "opencode" / "plugins" / "work-guard").exists())
            self.assertTrue((skills_dir / "demo-skill").is_symlink())
            self.assertTrue((skills_dir / "local-only" / "SKILL.md").is_file())
            self.assertNotIn("Follow work rules.", (home / "AGENTS.md").read_text(encoding="utf-8"))

    def test_opencode_agent_wrapper_generated(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = make_base(Path(td) / "base")
            adapters_path = base / "adapters.toml"
            adapters_path.write_text(
                adapters_path.read_text(encoding="utf-8").replace(
                    'agents_target = "{home}/.config/opencode/agents"'.replace("{home}", str(base / "_home")),
                    'agents_format = "generated-wrapper"\nagents_target = "' + str(base / "_home") + '/.config/opencode/agents"',
                ),
                encoding="utf-8",
            )
            hub = hub_cli.load_hub_manifest(base)
            out = Path(td) / "release"
            hub_cli.compose_release(hub, (), out)
            wrapper = out / "adapters" / "opencode" / "agents" / "helper.md"
            self.assertTrue(wrapper.is_file())
            text = wrapper.read_text(encoding="utf-8")
            self.assertIn("mode: subagent", text)
            self.assertIn("Helper agent", text)

    def test_env_overlay_composes_cleanly(self) -> None:
        ov_env = os.environ.get("SANDY_STACK_TEST_OVERLAY")
        if not ov_env:
            self.skipTest("SANDY_STACK_TEST_OVERLAY not set")
        ov_path = Path(ov_env).expanduser().resolve()
        with tempfile.TemporaryDirectory() as td:
            hub = hub_cli.load_hub_manifest(HUB_ROOT)
            ov = hub_cli.load_overlay(ov_path)
            meta = hub_cli.compose_release(hub, (ov,), Path(td) / "composed")
            self.assertGreater(meta["counts"]["skills"], 84)

    def test_profile_exclude_skills(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            base = make_base(t / "base")
            (base / "skills" / "gws-gmail").mkdir(parents=True)
            (base / "skills" / "gws-gmail" / "SKILL.md").write_text(
                "---\nname: gws-gmail\ndescription: Gmail skill excluded by profile glob.\n---\nBody\n",
                encoding="utf-8",
            )
            ov = make_overlay(t / "ov")
            profile_path = t / "profile.toml"
            profile_path.write_text(
                f'schema = "sandy-stack.profile.v1"\n'
                f'id = "test-exclude"\n'
                f'state_root = "{t / "state"}"\n'
                f'overlays = ["{ov}"]\n'
                f'exclude_skills = ["gws-*"]\n',
                encoding="utf-8",
            )
            prof = hub_cli.load_profile(profile_path)
            self.assertEqual(prof.exclude_skills, ("gws-*",))
            meta = hub_cli.compose_release(
                hub_cli.load_hub_manifest(base),
                (hub_cli.load_overlay(ov),),
                t / "out",
                exclude_skills=prof.exclude_skills,
            )
            self.assertFalse((t / "out" / "skills" / "gws-gmail").exists())
            self.assertTrue((t / "out" / "skills" / "demo-skill").is_dir())
            self.assertTrue((t / "out" / "skills" / "work-skill").is_dir())
            self.assertNotIn("skills/gws-gmail", meta["provenance"])
            self.assertEqual(meta["counts"]["skills"], 2)


if __name__ == "__main__":
    unittest.main()
