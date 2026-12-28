# Local patches on imported skills

Most skills under `skills/` are vendored from seven upstream packs:

- `https://github.com/cursor/plugins/tree/main/pstack`
- `https://github.com/cursor/plugins/tree/main/cursor-team-kit`
- `https://github.com/mattpocock/skills`
- `https://github.com/DietrichGebert/ponytail`
- `https://github.com/t3dotgg/tstack` (`catch-up` and `leaving-pr-comments` only)
- `https://github.com/googleworkspace/cli` (`skills/`, 69 skills kept from v0.22.5 / `a03c82b`; dropped admin-reports, chat, classroom, keep, events, modelarmor, shared-drive, and chat-dependent/admin personas)
- `https://github.com/anomalyco/blood` (`skills/blood/`, vendored unchanged from the v0.0.24 toolchain archive)

A refresh imports upstream first, then re-applies the patches below. Check this list before and after every refresh so local patches are not silently overwritten.

| Path | Upstream | Patch | Why |
|---|---|---|---|
| `skills/poteto-work/SKILL.md` | none, hub-written | Whole file | Two-phase entry point: `grill-with-docs` then `poteto-mode`. |
| `skills/poteto-mode/SKILL.md` | pstack | Subagents section; skill triggers | Delegates run on `rules/t3-subagents.mdc` lanes. Commit and shipping triggers name vendored `deslop`, `control-ui`, and `control-cli`. |
| `skills/how/SKILL.md` | pstack | Harness mapping paragraph | Maps Task subagents to `delegate_task` on non-Cursor harnesses. |
| `skills/diagnose/SKILL.md` | pstack | Whole file, one-line router | Routes to `diagnosing-bugs` so both triggers share one loop. |
| `skills/to-issues/SKILL.md` | pstack | Whole file, one-line router | Routes to `to-tickets` so both triggers share one flow. |
| `skills/tdd/SKILL.md` | pstack + Matt files | Reference links to `tests.md` and `mocking.md` | Keeps sibling Matt reference files reachable. |
| `skills/teach/SKILL.md` | pstack + Matt files | Reference formats section | Keeps sibling Matt format files reachable. |
| `skills/poteto-agent/SKILL.md` | none, hub-written | Whole file | Stays aligned with `agents/poteto-agent.md`. |
| `skills/poteto-mode/playbooks/opening-a-pr.md` | pstack | Drop `cursor-team-kit` plugin attribution; target integration branch; post-creation review pointer | Uses vendored skills and forbids stacked PRs on feature branches. |
| `skills/poteto-mode/playbooks/perf-issue.md` | pstack | Database-agnostic SQL-rewrite parity paragraph | Work-specific DB checks live in overlays instead of the shared base. |
| `skills/deslop/SKILL.md`, `skills/control-ui/SKILL.md`, `skills/control-cli/SKILL.md` | cursor-team-kit | Whole files, vendored unchanged | `poteto-mode` invokes them directly without a Cursor plugin install. |
| `skills/poteto-help/SKILL.md` | pstack | Upstream GitHub doc links; control skills marked vendored | Avoids dead relative links. |
| `skills/pr/SKILL.md` | mattpocock | `metadata.source` block with `mode: copy` | Records vendored copy. |
| `skills/how/SKILL.md`, `why`, `tdd`, `typescript-best-practices` | pstack | Drop `disable-model-invocation: true` | Keeps them model-visible for routing skills. |
| `skills/unslop/SKILL.md` | pstack | Drop `alwaysApply: true` | `rules/unslop.mdc` owns the always-on rule; the skill stays on-demand for its numbered catalog. |
| `skills/ponytail/SKILL.md`, `skills/ponytail-review/SKILL.md` | DietrichGebert/ponytail | Add `disable-model-invocation: true` | Keeps both slash-only unless called explicitly. |
| `skills/statechart/scripts/test/cli.test.ts` | pstack | `fs.realpathSync(second)` for symlink target | Fixes macOS `/var` -> `/private/var` relative symlink bug. |
| `skills/statechart/scripts/test/render.test.ts` | pstack | Deleted (keep `render.slow.ts`) | Avoids running 500-chart fuzz rendering twice in default gate. |
| `skills/poteto-mode/references/principles.md` | pstack | Consolidated 24 `principle-*` skills | Removes 24 redundant skill dirs while preserving `#principle-<slug>` anchors. |
| `skills/poteto-mode/scripts/package.json` | pstack | `bun test --timeout 20000` | Prevents flaky timeouts on git subprocess tests. |
| `skills/retro/SKILL.md` | mattpocock | Session-log paragraph using `SANDY_STACK_REPO` | Points to `tools/bin/session-log.py` and `check-inline-python.py`. |
| `skills/promote-correction/SKILL.md` | none, hub-written | Points to `sandy-stack` verify/sync | Replaces legacy control repo command. |
| `skills/catch-up/SKILL.md`, `skills/leaving-pr-comments/SKILL.md` | tstack | Whole files, vendored unchanged | `catch-up` delegates GitHub comments to `leaving-pr-comments`. |
| `skills/blood/**` | anomalyco/blood | Whole directory, vendored unchanged | Blood compiler skill (`SKILL.md`, `references/`, `examples/`) from the v0.0.24 toolchain archive. |

Hub-owned files that no upstream refresh may overwrite: `rules/t3-subagents.mdc`, `rules/pstack-models.mdc`, `policy/AGENTS.md`, `agents/poteto-agent.md`, and `hub.toml`.
