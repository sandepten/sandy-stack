# OpenCode plugin hooks

A short reference for the OpenCode plugin surface this repo needs. Read it before writing or changing a plugin. Source: `https://opencode.ai/docs/build/plugins/server`.

## Loading a local plugin

A directory under `~/.config/opencode/plugins/<name>/` with an `index.ts` loads automatically. No `package.json` is needed when the file is named `index`. To load a plugin from another path, add the absolute path to `plugins` in `~/.config/opencode/opencode.json(c)`:

```jsonc
{
  "plugins": ["/absolute/path/to/plugin"]
}
```

Config changes reload without a restart.

## Minimal shape

Export an object with `id` and `setup`. `Plugin.define` from `@opencode/plugin` only adds typing, so a plain object avoids the dependency:

```ts
export default {
  id: "example",
  async setup(ctx) {
    await ctx.tool.hook("execute.before", (event) => {
      if (event.tool === "read") console.log(event.input)
    })
  },
}
```

## Hook entry points

| Domain | Hook | Fires |
|---|---|---|
| `ctx.tool` | `execute.before` | before a tool runs, with `event.tool` and `event.input` |
| `ctx.tool` | `execute.after` | after a tool runs, with `event.status`, `event.result`, `event.error` |
| `ctx.session` | `prompt` | on prompt admission, mutable `event.prompt` |
| `ctx.session` | `context` | before a model call, mutable `event.system`, `event.tools`, `event.options` |
| `ctx.shell` | `create.before` | before a shell command runs, with `event.command` |
| `ctx.permission` | `evaluate` | during a permission decision |

Every hook returns a registration whose `dispose()` removes it.

## The delegation guard

`tools/opencode/delegation-guard/index.ts` rejects the native `subagent` tool in a T3 session, where `delegate_task` exists and native children spend the orchestrator budget. `policy/AGENTS.md` and `rules/t3-subagents.mdc` explicitly override T3 Code's generic "use your native tool" bullet so agents call `delegate_task` directly instead of hitting the guard error. Its sibling `models.ts` is the single source of truth for the model each delegate role runs on; the guard builds its `delegate_task` targets from there, and docs name roles rather than repeating model ids. Currently `DELEGATE_FALLBACK_MODELS` aliases the primary target because no distinct fallback model is configured; report an outage rather than retrying the same model.

`bin/sandy-stack sync --profile <profile> --apply` links `~/.config/opencode/plugins/delegation-guard` (plus any overlay plugins) through `releases/current/tools/opencode/<name>` so uncommitted edits never break OpenCode. Do not symlink directly to the mutable checkout.

It fails open. Any tool name it does not recognise passes through untouched, and a load error in the plugin must never take tools away. Keep that property when editing it.

## Overlay plugins

Domain overlays can ship additional plugins under `tools/opencode/<name>/` (for example a monorepo search guard). `bin/sandy-stack` merges and links them automatically alongside the base plugins.
