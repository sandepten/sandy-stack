---
name: promote-correction
description: Use when the user says add in AGENTS.md, never make this mistake again, add this rule, encode this, why did this take so long, or categorize tool calls.
---

# Promote correction

## Decision tree

| If constraint is… | Put it in… |
|-------------------|------------|
| Cross-hub, always true (env, YAGNI, T3 subagent lanes) | `policy/AGENTS.md` |
| Always-on rule for harnesses that read `.mdc` | `rules/<name>.mdc` |
| Subagent lane routing, effort cap, delegation mode | `rules/t3-subagents.mdc` |
| Hub search / track-only | That hub’s `AGENTS.md` or `.cursor/rules/search-scope.mdc` |
| Multi-step playbook | New/updated **skill** under `skills/` |
| One-off ticket process | wayfinder map / `.scratch` issue — not AGENTS |

## Must

1. Draft the exact markdown snippet.
2. Place it; avoid duplicating existing sections.
3. Prefer imperative, short tone.
4. Prefer glob-scoped or description-triggered skills over new alwaysApply rules unless safety-critical.
5. Home paths are generated adapters. Never edit `~/AGENTS.md`, `~/.cursor/rules/`, or `~/.agents/skills/` directly. Edit `sandy-stack` (or the active overlay repo for domain-specific rules), run `bin/sandy-stack verify`, commit, and re-run `bin/sandy-stack sync --profile <profile> --apply`.

## Tool-call retro (P4)

When the user says a task dragged, asks why so many tools, or to categorize tool calls:

1. Group this session’s tool calls into **helpful / redundant / harmful**.
2. Call out top waste (parent monorepo search, wrong env, extra subagents, speculative reads).
3. If a pattern will recur, propose **one** harness fix (trigger line, rule, or AGENTS bullet) — don’t alwaysApply meta-audit instructions.
