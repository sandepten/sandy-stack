# sandy-stack

Reusable, machine-agnostic base repository for Sandeep's standing agent policy, skills, rules, agents, and idempotent sync tooling.

## Rules for editing this repository

- Keep this repository free of work-specific names, URLs, credentials, internal repo paths, or machine-specific home paths. Put those in separate overlay repositories.
- Run `bin/sandy-stack skills-index --write` after adding, renaming, or re-describing a skill.
- Enable the tracked pre-commit hook once per clone: `git config core.hooksPath .githooks`. It runs `bin/sandy-stack verify` (including any terms listed in `SANDY_STACK_FORBIDDEN_TERMS` or `~/.config/sandy-stack/forbidden-terms.txt`).
- Run `bin/sandy-stack verify` and `python3 -m unittest discover -s tests` before committing.
- Never commit secrets, proxy tokens, or local profiles with private paths.
