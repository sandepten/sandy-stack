# Shell recipes

## Pipe data to Python without replacing Python source

Run Python filters through `tools/bin/run-py.sh`. It executes a script file or reads one from stdin and removes its temporary copy. When the script also reads piped data, pass the script as a file so stdin stays available for the data.

```bash
filter="$(mktemp)"
cat >"$filter" <<'PY'
import json
import sys

for row in json.load(sys.stdin):
    print(row["id"])
PY
cmd | tools/bin/run-py.sh "$filter"
rm -f "$filter"
```

For short filters that do not read piped input, feed the script to `tools/bin/run-py.sh` on stdin. Do not pass inline Python source with `-c` or a bare `-`; `tools/bin/check-inline-python.py` reports those after a session and the OpenCode inline-Python guard blocks them at call time.

```bash
tools/bin/run-py.sh <<'PY'
print("ok")
PY
```

## Keep scratch files in a per-task directory

The shared temp directory survives across tasks, so a file from an earlier run can look like this run's output, and a name collision can silently replace one. Give every task its own directory and name it in the command that writes there:

```bash
scratch="/private/var/folders/b5/grsmz63j38ld7h1tkvs_kzs9cnz36l/T/opencode/$(date +%Y%m%d)-<task-slug>"
mkdir -p "$scratch"
curl -o "$scratch/engine.gz" ...
```

Write the full path in each command instead of `cd`-ing into it, so a later call that starts in another directory cannot read a stale file by the same short name. Delete the directory at the end of the task.

## Search piped output with rg.sh --stdin

Piped output such as `git show origin/sit:<path>` has no file path, so search it through the guard instead of raw `rg`:

```bash
git show origin/sit:libs/Foo.java | tools/bin/rg.sh --stdin -n pattern
```

A piped stdin with no path argument is detected automatically, so `git show ... | rg.sh -n pattern` works without the flag too. `--stdin` skips the workspace-root and stale-checkout guards, which only apply to filesystem paths. Explicit path arguments still get the root guard, and `--replace` is still refused. Pass `--stdin` explicitly when the input is redirected from a file or the pipe is hidden; a filesystem search still names one workspace folder.

## Keep search output narrow

Search `.scratch/` only when the task is about that scratch data; otherwise add `--glob '!.scratch/**'` or scope to one workspace folder. For long log, JSON, or SQL lines, add `--max-columns 240 --max-columns-preview` so one match cannot flood the context. Locate a line with `rg -n` first, then read only its range.

## Scope rg.sh to one service folder

`rg.sh` refuses a monorepo or checkout root. Name one service or workspace folder, not the monorepo root:

```bash
rg '<pattern>' <service-or-module-dir> --glob '!**/target/**' --glob '!.git/**'
```

## Find T3 tool calls once

In OpenCode Code Mode, T3 tools live under one `tools["t3-code-<instance>"]` server object in `execute`. Call names such as `orchestrator_capabilities`, `delegate_task`, `t3_thread_organize`, `link_pull_request`, `link_issue`, and `t3_background_wait` directly on that object. Resolve the instance once per thread. A catalog `search` by name returns every matching tool's full signature, so pass `limit: 1` and search only when a signature is genuinely unknown.

## Construct agent payloads

Do not put backticks inside a JavaScript template literal. Build the prompt from an array and `join`, or serialize data with `JSON.stringify`.

```javascript
const prompt = [
  "Read the instructions first.",
  "",
  originalProblem,
].join("\n");
```

Where shell snippets are linted, run ShellCheck `SC2259` for commands that combine piped stdin with heredoc input.

## Bound expensive searches before they run

Bound every search that can fan out — in a pod, in git history, or on disk — with a scoped path, a result limit, and a timeout, so a bad pattern fails fast instead of eating the turn:

- **Container/pod log searches.** Name one pod and one targeted in-pod path, never a whole filesystem, and cap both time and output:

  ```bash
  kubectl exec <pod> -- timeout 30 grep -n '<pattern>' /app/logs/<one-file> | head -n 50
  ```

  If the image has no `timeout`, the shell tool's own timeout is the bound: keep the path narrow and the output capped either way.

- **Disk searches.** Never `find $HOME` (or `find /`): it walks caches, `node_modules`, and every checkout on the machine. Use `tools/bin/fd.sh` or `tools/bin/rg.sh` scoped to one workspace or service folder, or a bounded `find <specific-dir> -maxdepth 2 -name '<name>'` when `find` is really the tool needed.

## Scope git history searches

Do not run `git log --all -S` or another whole-history search over a huge monorepo root. Name the subtree path, limit the result count, and bound the runtime (`timeout` where available, otherwise the shell tool's timeout):

```bash
git log --all --oneline -- <subdir>
timeout 60 git log --all --oneline -S'<text>' -n 20 -- <subdir>
```

Use `git log -S<text> -- <path>` when the text search is needed.

For git automation that must never prompt for credentials, set `GIT_TERMINAL_PROMPT=0` so a stale credential fails fast with an auth error instead of hanging on a prompt nobody will answer:

```bash
GIT_TERMINAL_PROMPT=0 git fetch origin <ref>
```

## Don't retry deterministic failures

A guard refusal (`run-py.sh` required, monorepo-root search refused, a shell timeout, or a missing file) is deterministic. Retrying the identical command spends another turn and produces the same answer. Fix the input first: choose `tools/bin/run-py.sh` for Python, scope to one workspace folder, or narrow the path. For read-only probes (kubectl, DB, logs, ADO GET), reuse the result you already have for that state instead of issuing the same call again; re-run only after the state changes (a new commit, pod, or environment) and only once.

## Capture a check's exit code without rerunning it

Piping a long check into `tail` loses its status, because the pipeline reports `tail`. Write the output to a file first, capture the status, then show the tail:

```bash
out="$(mktemp)"
pnpm check >"$out" 2>&1
status=$?
tail -40 "$out"
echo "exit=$status"
```
