# sandy-stack

Reusable, machine-agnostic base repository for Sandeep's standing agent policy, skills, rules, agents, and idempotent sync tooling.

## Rules for editing this repository

- Keep this repository free of work-specific names, URLs, credentials, internal repo paths, or machine-specific home paths. Put those in separate overlay repositories.
- Run `bin/sandy-stack skills-index --write` after adding, renaming, or re-describing a skill.
- Run `bin/sandy-stack verify` and `python3 -m unittest discover -s tests` before committing.
- Never commit secrets, proxy tokens, or local profiles with private paths.
