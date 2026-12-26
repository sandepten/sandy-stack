### Opening a PR

Invoked at the end of every other playbook.

Work from a git worktree off trunk, and keep unrelated work out of it. Rebase into small, landable commits. Run **deslop** over the diff before commit.

Title: `type(scope): subject`, naming a real symbol when one carries the change. Body: a one-minute briefing under 40 lines with these `##` headings in order, dropping empty ones: `## Why`, `## What changed`, `## Scope`, `## Tradeoffs` (only rejected alternatives a reviewer would otherwise ask about), `## Blast Radius`, `## Verification`.

Target the repository integration branch (for example `main`, or the integration branch declared by the repo or active overlay). Never target a feature branch or stack PRs on a feature branch; open follow-ups against integration after earlier work lands, or include dependent changes in one PR. Open PRs ready, through the run's PR tool with `draft: false`. Without one, use `gh pr create` without `--draft`, or `origin pr create --status open` when Origin's CLI resolves the repository. Opening a PR does not start a babysit.

After creation, run the post-creation review rule [`rules/pr-review-after-create.mdc`](../../../rules/pr-review-after-create.mdc): one fresh `ponytail-review` subagent with the exact inputs. Do not substitute a generic review.
