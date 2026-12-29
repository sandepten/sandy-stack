---
name: ticktick
description: "Manage TickTick tasks, todos, lists, tags, habits, focus records, countdowns, and connected calendars via the TickTick MCP server. Use when the user mentions TickTick, tasks, todos, reminders, habits, Pomodoro or focus sessions, or countdowns."
---

# TickTick MCP

Interact with TickTick through its Streamable HTTP MCP endpoint at `https://mcp.ticktick.com` (docs: <https://help.ticktick.com/articles/7438129581631995904>). TickTick MCP uses Streamable HTTP only; SSE clients are not supported.

## Tools and auth

Prefer native `ticktick` MCP tools if they are already loaded in the session.

Otherwise call the same server with the bundled dependency-free client `<skill-dir>/scripts/ticktick_mcp.py` (usually `~/.agents/skills/ticktick/scripts/ticktick_mcp.py`):

- Token lookup order: `TICKTICK_TOKEN`, `TICKTICK_TOKEN_FILE`, then `~/.config/ticktick-mcp/token` (mode `0600`).
- Never print, echo, log, or commit the token.
- If no token exists, ask the user to create one in the TickTick web app under **Settings > Account & Security > API Token** and save it to `~/.config/ticktick-mcp/token` with `chmod 600`.

```bash
TT="python3 $HOME/.agents/skills/ticktick/scripts/ticktick_mcp.py"

$TT ping
$TT tools
$TT schema create_task
$TT details create_task
$TT call list_projects
$TT call list_undone_tasks_by_time_query - <<'JSON'
{"query": "today"}
JSON
```

The script returns parsed JSON on stdout (a JSON array when TickTick returns multiple content items such as project or task lists). Exit code 1 means an HTTP, RPC, or tool error; exit code 2 means bad CLI arguments or a missing token.

## Tool map

The server exposes 63 tools. Run `$TT tools` for the live list and `$TT details <tool_name>` before unfamiliar or complex calls; the server's `tools/list` omits supplementary schema notes.

| Area | Tools |
| --- | --- |
| Task queries | `search_task`, `search`, `get_task_by_id`, `fetch`, `get_task_in_project`, `list_undone_tasks_by_time_query`, `list_undone_tasks_by_date`, `list_completed_tasks_by_date`, `filter_tasks` |
| Lists, sections, folders | `list_projects`, `get_project_by_id`, `get_project_with_undone_tasks`, `create_project`, `update_project`, `list_project_members`, `list_columns`, `create_column`, `update_column`, `list_project_groups`, `create_project_group`, `update_project_group`, `delete_project_group` |
| Task writes | `create_task`, `batch_add_tasks`, `update_task`, `batch_update_tasks`, `move_task`, `complete_task`, `complete_checklist_item`, `complete_tasks_in_project`, `delete_task` |
| Collaboration and tags | `assign_task`, `unassign_task`, `get_comment`, `add_comment`, `delete_comment`, `list_tags`, `create_tag`, `rename_tag`, `update_tag`, `delete_tag` |
| Attachments and prefs | `get_task_attachments`, `get_task_attachment_download_url`, `get_user_preference` |
| Habits | `list_habits`, `list_habit_sections`, `get_habit`, `create_habit`, `update_habit`, `get_habit_checkins`, `upsert_habit_checkins` |
| Focus records | `get_focuses_by_time`, `get_focus`, `create_focus`, `update_focus`, `delete_focus` |
| Calendars and countdowns | `list_calendar_accounts`, `list_calendars`, `query_calendar_events`, `list_countdowns` |
| Meta | `get_tool_details`, `open_workspace`, `open_task_detail` |

## Rules and limits

- Check `get_user_preference` when creating or filtering by dates so timestamps match the account timezone.
- Fetch IDs first (`list_projects`, `search_task`, `list_undone_tasks_by_time_query`) instead of guessing project, task, column, tag, or habit IDs.
- Run `details <tool_name>` (`get_tool_details` with snake_case `tool_name`) before complex writes such as recurring tasks, checklists, habits, or focus records.
- In `update_task` and `batch_update_tasks`, omitted fields stay unchanged and `null` clears clearable fields.
- Confirm with the user before destructive actions: `delete_task`, `delete_tag`, `delete_project_group`, `delete_comment`, `delete_focus`.
- Known limits from TickTick MCP:
  - `list_undone_tasks_by_time_query`: `today`, `last24hour`, `last7day`, `tomorrow`, `next24hour`, `next7day`.
  - `list_undone_tasks_by_date`: max 14-day range.
  - `complete_tasks_in_project`: max 20 tasks per call.
  - `add_comment`: plain text, max 1024 characters.
  - `upsert_habit_checkins`: past 90 days only.
  - `get_focuses_by_time`: max 1 month; `create_focus`: type `0` (pomodoro, max 3h) or `1` (timing, max 12h); `update_focus` cannot change duration.
  - `query_calendar_events`: max 3-month range.
  - `get_task_attachment_download_url`: requires TickTick Premium.

## Native MCP setup (optional)

Clients that support Streamable HTTP can connect directly to `https://mcp.ticktick.com` with OAuth (recommended) or a Bearer token header (`Authorization: Bearer <token>`):

- Claude Code: `claude mcp add --transport http ticktick https://mcp.ticktick.com`
- Codex CLI: `codex mcp add ticktick --url https://mcp.ticktick.com`
- Cursor (`.cursor/mcp.json`): `{"mcpServers":{"ticktick":{"type":"http","url":"https://mcp.ticktick.com"}}}`
- VS Code (`.vscode/mcp.json`): `{"servers":{"ticktick":{"type":"http","url":"https://mcp.ticktick.com"}}}`
- Antigravity (`mcp_config.json`): `serverUrl` set to `https://mcp.ticktick.com` with `Authorization` Bearer header.

Keep Bearer tokens out of git-tracked config files.
