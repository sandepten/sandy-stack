# Overlay contract

`sandy-stack` is the shared, machine-agnostic base. Overlays are separate repositories or directories that inject machine-specific or work-specific context into `sandy-stack` at render time.

Nothing from an overlay is ever copied back into `sandy-stack`.

## Schema (`overlay.toml`)

```toml
schema = "sandy-stack.overlay.v1"
id = "my-overlay"

# Optional policy fragment appended to base policy/AGENTS.md
policy = "policy/AGENTS.md"

# Optional asset directories (merged by name on top of base)
rules_dir = "rules"
agents_dir = "agents"
skills_dir = "skills"
guides_dir = "guides"
docs_dir = "docs"
tools_dir = "tools"
plugins_dir = "tools/opencode"

# Optional extra directories copied straight into the composed release root
extra_dirs = ["repos", "tracks", "config", "probes"]

# Explicit opt-in to replace an asset owned by base or an earlier overlay.
# Without an entry here, any collision fails render and sync.
overrides = []
```

All paths are relative to the overlay root and cannot escape it (`..` and absolute paths are rejected).

## Machine profile (`profile.toml`)

Each machine keeps one profile (usually at `~/.config/sandy-stack/profile.toml`, outside git):

```toml
schema = "sandy-stack.profile.v1"
id = "work-laptop"
state_root = "~/.local/state/sandy-stack"

# Ordered list of overlay directories to compose on top of sandy-stack.
# Later overlays win only for paths listed in their `overrides`.
overlays = [
  "~/code/my-work-overlay",
]

# Optional subset of harnesses from adapters.toml to link on this machine.
enabled_harnesses = ["cursor", "claude", "opencode", "codex", "gemini", "t3"]

# Optional extra policy symlink targets (for example ~/GEMINI.md).
extra_policy_links = []
```

On personal machines, `overlays` can be `[]` or point at a homelab overlay. On a work laptop, `overlays` points at your private work overlay repository.

## Composition rules

1. `policy/AGENTS.md` in the release is base `policy/AGENTS.md`, followed by each overlay's policy file under a `<!-- overlay:<id> -->` marker.
2. `rules/`, `agents/`, `skills/`, `guides/`, `docs/`, and `plugins` merge by entry name. A duplicate name from an overlay fails unless listed in `overrides` (for example `rules/pr-links.mdc` or `skills/retro`).
3. `tools/` merges per relative file path so base tools (`run-py.sh`, `check-inline-python.py`, `session-log.py`, `measure-screenshot.py`) and overlay tools coexist in the same `tools/` tree.
4. `extra_dirs` copy to the release root. If two overlays declare the same `extra_dir`, their files merge per relative path and conflicts fail unless overridden.
5. `release.json` records the SHA-256 digest of the composed tree, the base digest, each overlay's id and digest, and the provenance of every asset.

## Idempotent sync behavior

- `bin/sandy-stack sync --profile <file>` is a dry run. It prints every planned link, update, prune, and collision without touching disk.
- `--apply` writes a content-addressed release at `<state_root>/releases/<digest>`, links individual entries under harness directories through `<state_root>/releases/current/...`, prunes stale symlinks that point into `<state_root>/releases/`, and swaps `<state_root>/releases/current` atomically last.
- Unmanaged real files and unrelated symlinks (for example machine-local skills installed separately) are never overwritten or pruned.
- Passing `--adopt` backs up any colliding unmanaged file under `<state_root>/backups/<timestamp>/` before replacing it with a symlink.
- Running `--apply` a second time with unchanged inputs is a no-op with exit code 0.

## Integrating an overlay on a new machine

1. Clone `sandy-stack` next to your overlay repository (never put the overlay inside `sandy-stack`).
2. Keep machine-local credentials, PATs, and kubeconfig paths strictly untracked outside `sandy-stack`.
3. Run `bin/sandy-stack render --out /tmp/composed-preview --overlay /path/to/overlay` to inspect the composed tree before syncing.
4. Create `~/.config/sandy-stack/profile.toml` pointing `overlays = ["/path/to/overlay"]` and run `bin/sandy-stack sync --profile ~/.config/sandy-stack/profile.toml` (dry run first) before `--apply`.
5. Keep your previous setup intact until one full session passes on the composed release.
6. Going forward, edit generic skills, rules, and policy in `sandy-stack` and push so all machines pull them. Edit domain-specific files only inside the overlay repo.
7. Run `bin/sandy-stack verify` before every commit. You can also set `SANDY_STACK_FORBIDDEN_TERMS=term1,term2` locally to reject private terms from entering `sandy-stack`.
