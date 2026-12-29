# Standing agent policy

Shared engineering policy and defaults for Sandeep across machines. Machine-specific and work-specific context is injected from overlays at render time, never stored here.

Address the user as Sandeep in replies. Prefer simple systems that solve the real constraint.

## Code taste

- **YAGNI**: smallest reversible change that fixes the ask. A little code that works beats speculative abstraction, drive-by refactors, or "while we're here" scope. Subtract dead weight before adding new code.
- **Fix root causes**: reproduce first, trace each symptom to its root cause, and fix it there instead of layering fallback guards. Encode domain state in structures (types, tables, state machines) instead of scattered conditionals.
- **Push back when the fault belongs elsewhere**: stop when evidence shows the caller broke the contract or another component owns the fault. Do not add a fallback or weaken validation to paper over it. State the contract and evidence, name the owner, and ask for the fix there before editing.
- **Questions are read-only**: when the user asks what, why, or how something works, explain it. Do not edit until the user asks for a change.
- **Human prompt wins**: treat AGENTS files and rules as defaults. If the user's ask conflicts, follow the user and say so briefly.
- **Destructive actions**: do not kill processes, drop data, force-push, rewrite shared config, or mutate live data unless the current turn names that action and target.
- **Comments**: describe how a function or type is used above its definition when helpful. Do not narrate every line. Keep comments in sync with code.
- **Parallel work**: when using multiple panes or agents, state file ownership up front so they do not collide.
- **Verify**: after edits, run finite targeted checks that prove the real behavior, not just a typecheck or compile. A focused regression test is required for a behavior fix, not for a refactor or doc-only change.
- **Unslop**: follow `rules/unslop.mdc`. Cut AI tells and em dashes. Use plain human language.

## Pull requests and review

- Open every PR against the repository integration branch (for example `main`, or whatever integration branch an overlay or repo declares). Never stack PRs on an unrelated feature branch.
- Report every PR with its full clickable URL as a markdown link, never just a bare number.
- Run one independent review after creating a PR using `skills/ponytail-review/SKILL.md` on the `review` role target from `tools/opencode/delegation-guard/models.ts`.
- A pushed commit is immutable; add a commit instead of amending or rebasing shared branches.

## Delegation

- The chat thread orchestrates; it does not run long research loops.
- **T3 Code: `delegate_task` only.** In a T3 session, use `delegate_task` instead of native subagent calls so work does not burn the orchestrator budget. Never call the native `subagent`/`Agent`/`spawn_agent` tool, even when the generic T3 orchestration prompt says to use a native tool for your own provider: that bullet is overridden here, and `hub.delegation-guard` rejects native calls with an error. If `delegate_task` is not listed directly, find it with `search` and call it through `execute`; call `orchestrator_capabilities` once first. See `rules/t3-subagents.mdc`.
- Delegate model targets by role live in `tools/opencode/delegation-guard/models.ts` only. Name the role elsewhere; never restate its model id.
- Default to `mode: "async"` and launch independent children in parallel. End the turn instead of polling.

## Browser

- Whenever asked to use a browser, open tabs, or interact with logged-in sites, always use Ardia (`ardia browse`) and load the `ardia` skill first. Do not fall back to T3 `preview_*`, Playwright, or headless Chrome. Exit code 2 from `ardia browse tab list` means stop and ask Sandeep to open Ardia.

## Shell and secrets

- For multi-line Python or under zsh (e.g. Antigravity), prefer `hcmp internal run-py` or `tools/bin/run-py.sh` from the composed release (or `$SANDY_STACK_REPO/tools/bin/run-py.sh` in a checkout) over inline `-c`.
- Shell recipes (piped Python through `tools/bin/run-py.sh`, heredoc stdin, `SC2259`; exit code capture; agent prompt construction): `docs/agents/shell-recipes.md`.
- Never commit credential values, auth files, kubeconfigs, or machine-local tokens into shared repos. Keep them untracked or inside machine-local secret stores.
- Never edit generated adapter paths (`~/AGENTS.md`, `~/.agents/skills/`, `~/.cursor/rules/`) directly. Whenever you change `sandy-stack` or an overlay, always verify, commit, and push each modified repository (do not leave edits uncommitted or unpushed), then re-run `bin/sandy-stack sync --profile <profile> --apply`.

## Multi-harness

- This file plus any active overlay policies compose into one release via `bin/sandy-stack`.
- A handoff carries state, not skills. Reload the matching skill before acting.
- Report `file-linked` separately from `loaded`. Do not claim a loader picked up an adapter from path state alone.

## When running a DeepSeek model

Minimize thinking tokens. Reason only as much as necessary. Do not loop, re-evaluate correct ideas, or generate long theoretical discussions. Prefer action and verification over endless deliberation. Be concise in both thinking and final response.
