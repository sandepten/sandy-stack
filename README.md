# sandy-stack

Shared, machine-agnostic base repository for agent skills, rules, standing policy, agents, and general tools. It runs idempotently across multiple machines (Linux desktop, Linux server, macOS laptop).

Machine-specific and work-specific context never lives here. It lives in separate overlay repositories and is composed into one deterministic release by `bin/sandy-stack`.

## Quick start

```bash
# 1. Enable the tracked pre-commit hook and verify the base repository
git config core.hooksPath .githooks
bin/sandy-stack verify

# 2. Scaffold a machine or work overlay in a separate folder/repo
bin/sandy-stack init-overlay --out ~/code/my-overlay --id my-overlay

# 3. Copy and edit a machine profile (kept outside git)
cp profiles/example.toml ~/.config/sandy-stack/profile.toml

# 4. Preview composition and adapter links (read-only)
bin/sandy-stack sync --profile ~/.config/sandy-stack/profile.toml

# 5. Apply atomically (idempotent; safe to re-run)
bin/sandy-stack sync --profile ~/.config/sandy-stack/profile.toml --apply
```

Add `--adopt` on first apply if unmanaged files already exist at adapter paths. Adopted files are backed up under `<state_root>/backups/<timestamp>/` before replacement.

## Layout

- `policy/AGENTS.md` - generic standing policy
- `policy/coverage.toml` - anchor checks ensuring rules survive on harnesses without rules loaders
- `rules/` - 6 generic rules
- `agents/` - 2 generic agent definitions (`comment-sicko`, `poteto-agent`)
- `skills/` - 84 generic skills, `collisions.toml`, and `LOCAL-PATCHES.md`
- `docs/SKILLS.md` - generated skill index (`bin/sandy-stack skills-index --write`)
- `docs/agents/` - generic shell recipes and OpenCode plugin hook docs
- `tools/bin/` - `run-py.sh`, `check-inline-python.py`, `session-log.py`, `measure-screenshot.py`
- `tools/opencode/` - `delegation-guard`, `inline-python-guard`
- `adapters.toml` - cross-platform harness target layout
- `bin/sandy-stack` - dependency-free Python 3 composer and idempotent sync CLI
- `OVERLAY-CONTRACT.md` - spec for injecting separate overlay repositories

## Tests

```bash
bin/sandy-stack verify
python3 -m unittest discover -s tests
```
