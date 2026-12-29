import re
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
RULE = (REPO_ROOT / "rules" / "t3-subagents.mdc").read_text(encoding="utf-8")
POLICY = (REPO_ROOT / "policy" / "AGENTS.md").read_text(encoding="utf-8")
REGISTRY_PATH = REPO_ROOT / "tools" / "opencode" / "delegation-guard" / "models.ts"
REGISTRY = REGISTRY_PATH.read_text(encoding="utf-8")
GUARD = (REPO_ROOT / "tools" / "opencode" / "delegation-guard" / "index.ts").read_text(encoding="utf-8")

EXPECTED_ROLES = {"research", "implementation", "review", "design", "test", "general"}
REGISTRY_MODEL_IDS = set(re.findall(r"\b(?:opencode(?:-go)?|vercel/deepseek)/[a-z0-9.\-]+", REGISTRY))
REGISTRY_NAMES = set(re.findall(r'name: "([^"]+)"', REGISTRY))


def registry_roles(export_name: str = "DELEGATE_MODELS") -> set[str]:
    block = REGISTRY.split(f"export const {export_name}", 1)[1].split("} as const", 1)[0]
    return set(re.findall(r"^\s+(\w+):", block, re.MULTILINE))


class T3SubagentsRuleTests(unittest.TestCase):
    def test_async_mode_does_not_tell_agents_to_poll_task_status(self) -> None:
        mode = RULE.split("## Mode", 1)[1].split("## Stay in this thread only for", 1)[0]
        self.assertIn("end the turn instead of polling", mode)
        self.assertIn("Do not poll `task_status`.", mode)
        self.assertNotIn("read `task_status` later", mode)
        self.assertNotIn("keep the `taskId` and read `task_status`", mode)

    def test_delegate_task_options_use_object_shape_everywhere(self) -> None:
        self.assertIn('"options": { "variant":', RULE)
        self.assertNotIn('"options": [{ "id": "variant"', RULE)
        self.assertNotIn('options: [{ id: "variant"', POLICY)
        self.assertNotIn('"options":[{"id":"variant"', GUARD)
        self.assertNotIn('"options": [{ "id": "variant"', GUARD)

    def test_registry_defines_a_target_for_every_delegate_role(self) -> None:
        self.assertEqual(registry_roles(), EXPECTED_ROLES)
        self.assertEqual(registry_roles("DELEGATE_FALLBACK_MODELS"), EXPECTED_ROLES)
        self.assertEqual(
            REGISTRY_MODEL_IDS,
            {"opencode-go/muse-ember-1.1", "vercel/deepseek/deepseek-v4.1-flash-1214"},
        )
        self.assertTrue(REGISTRY_NAMES, "registry must name each model")
        self.assertRegex(REGISTRY, r'providerInstanceId: "[^"]+"')
        self.assertRegex(REGISTRY, r'variant: "[^"]+"')

    def test_high_intelligence_lane_has_its_own_target(self) -> None:
        self.assertIn("export const HIGH_INTELLIGENCE_TARGET", REGISTRY)
        self.assertIn("DEEPSEEK_V4_1_FLASH_1214_MAX", REGISTRY)
        self.assertIn("highIntelligenceTargetJson", GUARD)

    def test_no_delegate_model_is_named_outside_the_registry(self) -> None:
        consumers = {
            "rules/t3-subagents.mdc": RULE,
            "policy/AGENTS.md": POLICY,
            "tools/opencode/delegation-guard/index.ts": GUARD,
            "docs/agents/opencode-plugin-hooks.md": (REPO_ROOT / "docs" / "agents" / "opencode-plugin-hooks.md").read_text(encoding="utf-8"),
            "skills/poteto-work/SKILL.md": (REPO_ROOT / "skills" / "poteto-work" / "SKILL.md").read_text(encoding="utf-8"),
        }
        for path, text in consumers.items():
            for model_id in REGISTRY_MODEL_IDS:
                self.assertNotIn(model_id, text, f"{model_id} is named in {path}; the registry is the only home for it")
            for name in REGISTRY_NAMES:
                self.assertNotIn(name, text, f"{name!r} is named in {path}; name the role, not the model")

    def test_guard_builds_its_targets_from_the_registry(self) -> None:
        self.assertIn('from "./models.ts"', GUARD)
        self.assertIn("targetJson(", GUARD)

    def test_guard_blocks_all_native_subagent_tool_names(self) -> None:
        blocked = GUARD.split("const BLOCKED =", 1)[1].split(";", 1)[0]
        for name in ("subagent", "agent", "spawn_agent"):
            self.assertIn(f'"{name}"', blocked)

    def test_native_subagent_is_not_tried_first_in_a_t3_session(self) -> None:
        self.assertIn("`delegate_task` is the only delegation tool", RULE)
        self.assertIn("do not try a native `subagent` first", RULE)
        self.assertNotIn("The harness's generic hint", RULE)
        self.assertIn("T3 Code's injected orchestration block", RULE)
        self.assertIn("That bullet does not apply in this hub", RULE)
        self.assertIn("overridden by this rule", RULE)

    def test_guard_overrides_the_generic_t3_subagent_instruction_in_context(self) -> None:
        self.assertIn('ctx.session.hook("context"', GUARD)
        self.assertIn("## Hub delegation override", GUARD)
        self.assertIn("Never call the native `subagent`", GUARD)
        self.assertIn("T3 Code orchestration instructions above", GUARD)

    def test_contradictory_native_child_cost_claim_is_removed(self) -> None:
        self.assertNotIn("rejected by the delegation guard", RULE)
        self.assertNotIn("native child still inherits the orchestrator budget", RULE)
        self.assertNotIn("native `subagent` still inherits the orchestrator budget", RULE)


if __name__ == "__main__":
    unittest.main()
