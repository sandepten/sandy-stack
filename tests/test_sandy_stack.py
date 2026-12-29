"""Tests for bin/sandy-stack base + overlay composition and idempotent sync."""

from __future__ import annotations

import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import shutil
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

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

    def test_verify_catches_bearer_and_basic_auth_headers(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = make_base(Path(td) / "base")
            hub = hub_cli.load_hub_manifest(base)
            (base / "docs" / "auth.md").write_text(
                "Authorization: " + "Bearer " + "abcdefghijklmnop" + "\n"
                "Authorization: " + "Basic " + "dXNlcm5hbWU6cGFzc3dvcmQ=" + "\n",
                encoding="utf-8",
            )
            findings = hub_cli.verify_base(hub)
            matches = [f for f in findings if f.startswith("secret match: docs/auth.md:")]
            self.assertEqual(len(matches), 2, findings)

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
            self.assertEqual(m1["provenance"]["tools/opencode/base-guard/index.ts"], "base:test-base")
            self.assertEqual(m1["provenance"]["tools/opencode/work-guard/index.ts"], "overlay:work")

            ov_bad = make_overlay(t / "ov-bad", ov_id="bad", duplicate_rule=True)
            with self.assertRaises(hub_cli.HubError):
                hub_cli.compose_release(hub, (hub_cli.load_overlay(ov_bad),), t / "out-bad")

            ov_ok = make_overlay(t / "ov-ok", ov_id="ok", overrides=["rules/keep-small.mdc"], duplicate_rule=True)
            m3 = hub_cli.compose_release(hub, (hub_cli.load_overlay(ov_ok),), t / "out-ok")
            self.assertEqual(m3["provenance"]["rules/keep-small.mdc"], "overlay:ok")

    def test_overlapping_plugins_dir_conflict_and_override_provenance(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            base = make_base(t / "base")
            ov = make_overlay(t / "ov")
            dup_dir = ov / "tools" / "opencode" / "base-guard"
            dup_dir.mkdir()
            (dup_dir / "extra.ts").write_text("export default { id: 'extra' };\n", encoding="utf-8")
            hub = hub_cli.load_hub_manifest(base)
            with self.assertRaises(hub_cli.HubError):
                hub_cli.compose_release(hub, (hub_cli.load_overlay(ov),), t / "out-fail")

            (ov / "overlay.toml").write_text(
                (ov / "overlay.toml").read_text(encoding="utf-8").replace(
                    "overrides = []",
                    'overrides = ["plugins/base-guard"]',
                ),
                encoding="utf-8",
            )
            meta = hub_cli.compose_release(hub, (hub_cli.load_overlay(ov),), t / "out-ok")
            self.assertEqual(
                sorted(p.name for p in (t / "out-ok" / "tools" / "opencode" / "base-guard").iterdir()),
                ["extra.ts"],
            )
            self.assertEqual(meta["provenance"]["tools/opencode/base-guard/extra.ts"], "overlay:work")
            self.assertNotIn("tools/opencode/base-guard/index.ts", meta["provenance"])

    def test_plan_dir_entries_prunes_when_source_missing(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            releases = t / "state" / "releases"
            current = releases / "current"
            target = t / "target"
            target.mkdir()
            stale = target / "ghost"
            os.symlink(current / "skills" / "ghost", stale)
            (target / "local-only").mkdir()
            actions = hub_cli.plan_dir_entries(target, t / "missing", current / "skills", releases, False, [])
            self.assertEqual([(a.kind, a.target) for a in actions], [("prune", stale)])

    def test_sync_prunes_last_plugin_when_all_removed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            base = make_base(t / "base")
            shutil.rmtree(base / "tools" / "opencode")
            ov = make_overlay(t / "ov")
            home = base / "_home"
            state = t / "state"
            profile = t / "profile.toml"
            profile.write_text(
                f'schema = "sandy-stack.profile.v1"\n'
                f'id = "test-plugins"\n'
                f'state_root = "{state}"\n'
                f'overlays = ["{ov}"]\n'
                f'enabled_harnesses = ["opencode"]\n',
                encoding="utf-8",
            )
            rc = hub_cli.main(["--repo", str(base), "sync", "--profile", str(profile), "--apply"])
            self.assertEqual(rc, 0)
            plugin_link = home / ".config" / "opencode" / "plugins" / "work-guard"
            self.assertTrue(plugin_link.is_symlink())

            profile.write_text(
                f'schema = "sandy-stack.profile.v1"\n'
                f'id = "test-plugins"\n'
                f'state_root = "{state}"\n'
                f'overlays = []\n'
                f'enabled_harnesses = ["opencode"]\n',
                encoding="utf-8",
            )
            rc = hub_cli.main(["--repo", str(base), "sync", "--profile", str(profile), "--apply"])
            self.assertEqual(rc, 0)
            self.assertFalse(plugin_link.is_symlink())
            self.assertFalse(plugin_link.exists())

    def test_backup_path_avoids_existing_destination(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            backup_root = t / "backups"
            backup_root.mkdir()

            link_src = t / "src-link"
            link_safe = str(link_src).lstrip("/").replace("/", "__")
            existing_link = backup_root / link_safe
            existing_link.write_text("older", encoding="utf-8")
            os.symlink("target-a", link_src)
            link_dst = hub_cli.backup_path(link_src, backup_root)
            self.assertFalse(link_src.is_symlink())
            self.assertTrue(link_dst.is_symlink())
            self.assertEqual(os.readlink(link_dst), "target-a")
            self.assertEqual(existing_link.read_text(encoding="utf-8"), "older")
            self.assertNotEqual(link_dst, existing_link)

            dir_src = t / "src-dir"
            dir_src.mkdir()
            (dir_src / "f").write_text("new", encoding="utf-8")
            dir_safe = str(dir_src).lstrip("/").replace("/", "__")
            existing_dir = backup_root / dir_safe
            existing_dir.mkdir()
            (existing_dir / "old").write_text("old", encoding="utf-8")
            dir_dst = hub_cli.backup_path(dir_src, backup_root)
            self.assertFalse(dir_src.exists())
            self.assertTrue((dir_dst / "f").is_file())
            self.assertTrue((existing_dir / "old").is_file())
            self.assertEqual(dir_dst.parent, backup_root)

    def test_repeated_adopt_same_timestamp_uses_separate_backups(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            base = make_base(t / "base")
            ov = make_overlay(t / "ov")
            home = base / "_home"
            home.mkdir()
            state = t / "state"
            (home / "AGENTS.md").write_text("old-a", encoding="utf-8")
            profile = t / "profile.toml"
            profile.write_text(
                f'schema = "sandy-stack.profile.v1"\n'
                f'id = "test-adopt"\n'
                f'state_root = "{state}"\n'
                f'overlays = ["{ov}"]\n'
                f'enabled_harnesses = ["claude"]\n',
                encoding="utf-8",
            )

            class FrozenDatetime(datetime):
                @classmethod
                def now(cls, tz=None):
                    return cls(2026, 1, 1, tzinfo=tz)

            with mock.patch.object(hub_cli, "datetime", FrozenDatetime):
                rc = hub_cli.main(["--repo", str(base), "sync", "--profile", str(profile), "--apply", "--adopt"])
                self.assertEqual(rc, 0)
                claude_md = home / ".claude" / "CLAUDE.md"
                claude_md.unlink()
                claude_md.write_text("old-b", encoding="utf-8")
                rc = hub_cli.main(["--repo", str(base), "sync", "--profile", str(profile), "--apply", "--adopt"])
                self.assertEqual(rc, 0)
            backup_dirs = sorted(p.name for p in (state / "backups").iterdir())
            self.assertEqual(len(backup_dirs), 2, backup_dirs)

    def test_prune_old_releases_warns_on_failure(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            releases = Path(td) / "releases"
            releases.mkdir()
            (releases / "keep").mkdir()
            for i in range(6):
                old = releases / f"old-{i}"
                old.mkdir()
                os.utime(old, (100 + i, 100 + i))
            err = io.StringIO()
            with mock.patch.object(hub_cli.shutil, "rmtree", side_effect=OSError("permission denied")):
                with contextlib.redirect_stderr(err):
                    hub_cli.prune_old_releases(releases, "keep")
            self.assertEqual(err.getvalue().count("WARNING: failed to prune old release"), 2, err.getvalue())
            self.assertIn("permission denied", err.getvalue())

    def test_init_overlay_escapes_id_in_toml(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "ov"
            weird = 'weird"\\\nid = "pwn'
            with contextlib.redirect_stdout(io.StringIO()):
                rc = hub_cli.main(["init-overlay", "--out", str(out), "--id", weird])
            self.assertEqual(rc, 0)
            data = hub_cli.read_toml(out / "overlay.toml")
            self.assertEqual(data["id"], weird)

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

    def test_sync_failure_keeps_previous_current_release(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            base = make_base(t / "base")
            ov = make_overlay(t / "ov")
            home = base / "_home"
            state = t / "state"
            profile = t / "profile.toml"
            profile.write_text(
                f'schema = "sandy-stack.profile.v1"\n'
                f'id = "test-current"\n'
                f'state_root = "{state}"\n'
                f'overlays = ["{ov}"]\n'
                f'enabled_harnesses = ["opencode"]\n',
                encoding="utf-8",
            )
            rc = hub_cli.main(["--repo", str(base), "sync", "--profile", str(profile), "--apply"])
            self.assertEqual(rc, 0)
            current = state / "releases" / "current"
            old_target = os.readlink(current)

            (ov / "policy" / "AGENTS.md").write_text("# Work overlay\n\nChanged policy.\n", encoding="utf-8")
            unmanaged = home / ".agents" / "skills" / "demo-skill"
            unmanaged.unlink()
            unmanaged.mkdir()
            (unmanaged / "SKILL.md").write_text("local", encoding="utf-8")

            with mock.patch.object(hub_cli, "backup_path", side_effect=OSError("disk full")):
                with self.assertRaises(OSError):
                    hub_cli.main(["--repo", str(base), "sync", "--profile", str(profile), "--apply", "--adopt"])
            self.assertEqual(os.readlink(current), old_target)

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
