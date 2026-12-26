---
name: poteto-work
description: Single entry for any bug, feature, or task. Grills to shared understanding with docs, then builds in poteto-mode style. Use for /poteto-work, work this, bug, feature, or any nontrivial work where you want interview plus disciplined build.
disable-model-invocation: true
---

# Poteto work

One skill for any bug, feature, or task. Two phases, in order. No shortcuts.

Do not duplicate the wrapped skills here. Read each one from disk when its phase starts, so updates to either apply automatically. Both phase skills carry `disable-model-invocation: true`, so the Skill tool refuses them and the read has to be explicit.

## Phase 1 — Sharpen

Read `../grill-with-docs/SKILL.md` beside this file in full and follow it verbatim. Its two dependencies, `grilling` and `domain-modeling`, are model-invocable. Load them only when the task needs a design interview.

Interview until the frontier is empty and the user confirms shared understanding. Update `CONTEXT.md` and offer ADRs inline as that skill prescribes. Do not write code in this phase. A prototype to settle an empirical fork is allowed only when it answers faster than asking.

**Read-only incident fast path.** A named failing run plus a request for a recommended fix is a diagnosis, not a design interview. Read the facts, present the cause and the smallest fix, and stop. Skip the scope round. Do not load `grilling` or `domain-modeling`.

## Phase 2 — Build

Read `../poteto-mode/SKILL.md` beside this file in full, including its inline Principles index, and follow it verbatim from there on. Its playbooks sit in `../poteto-mode/playbooks/`, and the principle leaf skills it names live at `~/.config/opencode/skills/principle-*`.

Match the task to its playbook, copy that playbook's steps into the todolist verbatim, and execute. Spawn code-writing delegates with `delegate_task` on the lanes, effort caps, and prompt requirements in `rules/t3-subagents.mdc` (role targets in `tools/opencode/delegation-guard/models.ts`). A delegate sees only its task prompt, so hand it the style explicitly: tell a poteto delegate to read `agents/poteto-agent.md` and the matched playbook in full before any work. When a skill prescribes `subagent_type: "<name>"`, translate it to a `delegate_task` prompt that tells the child to read `agents/<name>.md` first, and respect what the skill prescribes.

## Rules

- Phase 1 always runs first, even when the task looks clear. A clear task just means a short grill.
- Never start Phase 2 until Phase 1's exit condition is met: frontier empty, user confirmed.
- If the task turns out to be read-only (a how/why question with no build), stop after Phase 1 with the cited answer.
- A pure how/why question fixes its own scope, so the frontier is empty at the goal question. Skip the scope round, find the facts, and stop after Phase 1 with the cited answer.
