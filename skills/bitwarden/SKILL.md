---
name: bitwarden
description: "Use the Bitwarden vault with the bw CLI: find logins, usernames, passwords, TOTP codes, API keys, secure notes and cards, generate passwords, and create or edit items. Use when the user mentions Bitwarden, a password, credentials, a login, 2FA or TOTP code, API key, token, secret, or storing or rotating a credential."
---

# Bitwarden

The `bw` CLI is logged in to the Bitwarden account. The unlocked session key is stored in `~/.config/bw/session` (mode `600`, machine-local, never commit it). Load it in the same shell call that runs `bw`:

```bash
export BW_SESSION="$(cat ~/.config/bw/session)"
```

Each shell call starts fresh, so keep the export and the `bw` command together. Never print the session key.

## Check the vault first

```bash
BW_SESSION="$(cat ~/.config/bw/session)" bw status
```

Expect `"status":"unlocked"`. If it says `locked` or `unauthenticated`, stop and ask Sandeep to refresh the session in his own terminal:

```bash
bw unlock --raw > ~/.config/bw/session && chmod 600 ~/.config/bw/session
```

If `bw status` says `unauthenticated`, he also needs `bw login` first. Never ask for or type the master password.

If an item is missing or may have changed on another device, pull fresh data first: `bw sync`.

## Look things up

Search metadata without printing passwords:

```bash
bw list items --search github | jq -r '.[] | "\(.id)\t\(.name)\t\(.login.username // "")\t\(.login.uris[0].uri // "")"'
```

Then retrieve only the field the task needs, by item ID or unique name:

```bash
bw get username "GitHub"
bw get password "GitHub"
bw get totp "GitHub"
bw get notes "GitHub"
bw get item "<item-id>"
```

- Quote names with spaces or punctuation. If a search matches several items, `bw get` errors; take the `id` from `bw list items --search ...`.
- `bw get item` returns JSON. Custom fields (API keys, tokens, recovery codes) are in `.fields[]`:

  ```bash
  bw get item "<item-id>" | jq -r '.fields[] | "\(.name): \(.value)"'
  ```

- Item types: 1 login, 2 secure note, 3 card, 4 identity. Folders: `bw list folders`. Organizations and collections: `bw list organizations`, `bw list collections`.
- Attachments: `bw get attachment <filename> --itemid <item-id> --output <path>`.
- Generate a password without saving it: `bw generate -ulns --length 24` (add `-p` for a passphrase).

## Create and edit items

Use `bw get template item` for a blank item shape and `bw get item <id>` for an existing one. `bw create` and `bw edit` take base64 JSON from stdin:

```bash
bw get item "<item-id>" | jq '...change only the fields you need...' | bw encode | bw edit item "<item-id>"
bw get template item | jq '...' | bw encode | bw create item
```

Start from the full existing item when editing so notes, URIs, custom fields and folder stay intact. Verify with `bw get item <id>`. Folders use `bw list folders`, `bw create folder`, `bw edit folder <id>`, `bw delete folder <id>`. Soft-delete an item with `bw delete item <id>`; `bw restore item <id>` untrashes it.

## Handling rules

- Fetch only the credential the task needs. Do not dump the vault to output (`bw list items` unfiltered, `bw export`).
- Do not print passwords, TOTP codes, tokens or keys in chat unless the user asked to see them. Pass them directly to the command that needs them, for example `docker login --password-stdin`, `curl -H "Authorization: Bearer ..."`, or an env var inside the same shell call.
- Keep secrets off command lines where `ps` can see them. Capture them into shell variables or pipe them instead.
- Never write secrets into git repos, notes, logs or scratch files. If a temp file is unavoidable, use `/tmp/opencode` with `chmod 600` and delete it afterwards.
- `bw export` creates an unencrypted vault file. Run it only if the user explicitly asks.
- Reading values, generating passwords and creating items are fine. Ask before destructive or irreversible actions: deleting or editing an existing credential, rotating a password, or removing folders.
