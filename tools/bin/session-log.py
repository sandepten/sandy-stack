#!/usr/bin/env python3
"""Print a compact tool-call log for one OpenCode session or T3 thread.

The retro skill reads a session to find wasted calls and navigation dead ends.
OpenCode and T3 Code store their logs in different databases, so the script
supports both:

    session-log.py --list
    session-log.py --session "$OPENCODE_SESSION_ID"
    session-log.py --session ses_abc --tools-only --limit 200
    session-log.py --t3-list
    session-log.py --t3-thread dcffdc0b-ca05-400a-b6d2-10c1903494c8

It is read-only. The OpenCode database defaults to
`~/.local/share/opencode/opencode.db`, or `$OPENCODE_DB`. The T3 database
defaults to `~/.t3/userdata/statev2.sqlite`, or `$T3_STATE_DB`.
"""
import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from session_db import (  # noqa: E402
    connect,
    default_db,
    default_t3_db,
    latest_session,
    list_sessions,
    list_t3_threads,
    resolve_session,
    resolve_t3_thread,
)

PROGRAM = "session-log"


def t3_item_summary(item_type: str, payload: dict, width: int) -> tuple[str, str]:
    if item_type == "command_execution":
        tool = "shell"
        summary = str(payload.get("input") or "").replace("\n", " ")
    elif item_type == "dynamic_tool":
        tool = str(payload.get("toolName") or "?")
        summary = json.dumps(payload.get("input") or {}, ensure_ascii=False)
    elif item_type in ("file_change", "file_search"):
        tool = item_type
        summary = str(payload.get("path") or payload.get("input") or "")
    elif item_type in ("assistant_message", "reasoning"):
        tool = item_type
        summary = str(payload.get("text") or "").replace("\n", " ")
    else:
        tool = item_type
        summary = ""
    if len(summary) > width:
        summary = summary[: width - 1] + "…"
    return tool, summary


def print_t3_thread(db: sqlite3.Connection, thread_id: str, args) -> None:
    meta = db.execute(
        "select title from orchestration_v2_projection_threads where thread_id = ?",
        (thread_id,),
    ).fetchone()
    print(f"thread {thread_id}  {meta[0] if meta else ''}")

    rows = db.execute(
        """
        select ordinal, type, status, payload_json
        from orchestration_v2_projection_turn_items
        where thread_id = ?
        order by ordinal
        limit ?
        """,
        (thread_id, args.limit),
    ).fetchall()

    for ordinal, item_type, status, payload_json in rows:
        if args.tools_only and item_type in ("assistant_message", "reasoning"):
            continue
        try:
            payload = json.loads(payload_json)
        except (TypeError, json.JSONDecodeError):
            continue
        tool, summary = t3_item_summary(item_type, payload, args.width)
        output = payload.get("output") or payload.get("text") or ""
        print(f"{ordinal:12} {(status or '?'):10} {tool:12} {len(str(output)):6}  {summary}")


def summarize_input(tool: str, value: dict) -> str:
    if tool == "shell":
        return str(value.get("command", "")).replace("\n", " ")
    if tool in ("read", "write", "edit"):
        return str(value.get("path", ""))
    if tool == "skill":
        return str(value.get("id", ""))
    if tool == "execute":
        return str(value.get("code", "")).replace("\n", " ")
    return json.dumps(value, ensure_ascii=False)


def output_size(state: dict) -> int:
    size = 0
    for content in state.get("content") or []:
        if content.get("type") == "text":
            size += len(content.get("text") or "")
    return size


def print_session(db: sqlite3.Connection, session_id: str, args) -> None:
    meta = db.execute(
        "select title from session_v2 where id = ?", (session_id,)
    ).fetchone()
    print(f"session {session_id}  {meta[0] if meta else ''}")

    rows = db.execute(
        """
        select m.seq, m.type, p.type, p.data
        from session_message m
        join session_part p on p.message_id = m.id
        where m.session_id = ?
        order by m.seq, p.ordinal
        limit ?
        """,
        (session_id, args.limit),
    ).fetchall()

    for seq, role, part_type, data in rows:
        try:
            part = json.loads(data)
        except (TypeError, json.JSONDecodeError):
            continue

        if part_type == "tool":
            state = part.get("state") or {}
            tool = part.get("name") or "?"
            status = state.get("status") or "?"
            summary = summarize_input(tool, state.get("input") or {})
            width = args.width
            if len(summary) > width:
                summary = summary[: width - 1] + "…"
            print(f"{seq:5} {role:9} tool {tool:8} {status:10} {output_size(state):6}  {summary}")
        elif part_type == "text" and not args.tools_only:
            text = (part.get("text") or "").replace("\n", " ")
            if len(text) > args.width:
                text = text[: args.width - 1] + "…"
            print(f"{seq:5} {role:9} text {text}")


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", default=os.environ.get("OPENCODE_SESSION_ID"))
    parser.add_argument("--db", default=str(default_db()))
    parser.add_argument("--list", action="store_true", help="list recent OpenCode sessions")
    parser.add_argument("--t3-thread", help="T3 thread id to print")
    parser.add_argument("--t3-db", default=str(default_t3_db()), help="T3 state database")
    parser.add_argument("--t3-list", action="store_true", help="list recent T3 threads")
    parser.add_argument("--tools-only", action="store_true", help="hide text parts")
    parser.add_argument("--limit", type=int, default=500, help="maximum parts to print")
    parser.add_argument("--width", type=int, default=120, help="input summary width")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)

    if args.t3_list:
        db = connect(Path(args.t3_db).expanduser(), PROGRAM)
        list_t3_threads(db, 20)
        return 0
    if args.t3_thread:
        db = connect(Path(args.t3_db).expanduser(), PROGRAM)
        print_t3_thread(
            db, resolve_t3_thread(db, args.t3_thread, PROGRAM, "--t3-list"), args
        )
        return 0

    db = connect(Path(args.db).expanduser(), PROGRAM)
    if args.list:
        list_sessions(db, 20)
        return 0
    if not args.session:
        args.session = latest_session(db, PROGRAM)

    print_session(db, resolve_session(db, args.session, PROGRAM, "--list"), args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
