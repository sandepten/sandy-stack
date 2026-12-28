#!/usr/bin/env python3
"""Report inline Python in one OpenCode session or T3 thread's shell calls.

The policy prefers `tools/bin/run-py.sh` for multi-line Python and zsh sessions
instead of `python3 -c` or `python3 - <<`. A PATH shim would also block the
tools that use inline Python internally, so this is a read-only session check
instead. Run it during a retro, or at the end of a long session.

    check-inline-python.py --session "$OPENCODE_SESSION_ID"
    check-inline-python.py --list
    check-inline-python.py --t3-list
    check-inline-python.py --t3-thread 9784468a-4223-4fa2-a7c9-574433431c83

Exit 0 when the session is clean, 1 when it used inline Python, 2 on a usage
error.
"""
import argparse
import json
import os
import re
import sqlite3
import sys
from pathlib import Path

PYTHON = re.compile(r"(?:.*/)?python3(?:\.\d+)?")
SHELL = re.compile(r"(?:.*/)?(?:bash|sh|zsh|dash|ksh)")
SHELL_C_OPTION = re.compile(r"-[A-Za-z]*c[A-Za-z]*")


def default_db() -> Path:
    override = os.environ.get("OPENCODE_DB")
    if override:
        return Path(override).expanduser()
    return Path("~/.local/share/opencode/opencode.db").expanduser()


def split_segments(line: str) -> list[list[str]]:
    """Split one shell line into command segments, ignoring quoted operators."""
    segments: list[list[str]] = []
    tokens: list[str] = []
    word: list[str] = []
    in_word = False
    quote = None
    i = 0
    n = len(line)

    def end_word() -> None:
        nonlocal word, in_word
        if not in_word:
            return
        tokens.append("".join(word))
        word = []
        in_word = False

    def end_segment() -> None:
        nonlocal tokens
        end_word()
        if tokens:
            segments.append(tokens)
            tokens = []

    while i < n:
        ch = line[i]
        if quote == "'":
            if ch == "'":
                quote = None
            else:
                word.append(ch)
            i += 1
            continue
        if quote == '"':
            if ch == "\\" and i + 1 < n and line[i + 1] in '"\\$`':
                word.append(line[i + 1])
                i += 2
                continue
            if ch == '"':
                quote = None
            else:
                word.append(ch)
            i += 1
            continue
        if ch in ("'", '"'):
            quote = ch
            in_word = True
            i += 1
            continue
        if ch == "\\" and i + 1 < n:
            word.append(line[i + 1])
            in_word = True
            i += 2
            continue
        if ch in (" ", "\t", "\r"):
            end_word()
            i += 1
            continue
        if ch in (";", "|", "&"):
            end_segment()
            i += 1
            continue
        word.append(ch)
        in_word = True
        i += 1
    end_segment()
    return segments


def segment_invokes_inline(tokens: list[str], depth: int) -> bool:
    """True when one segment invokes Python inline, including shell payloads."""
    if not tokens or depth > 8:
        return False
    command = tokens[0]
    if command.endswith("run-py.sh"):
        return False

    if PYTHON.fullmatch(command):
        if len(tokens) < 2:
            return False
        first = tokens[1]
        return first == "-" or first.startswith("-c")

    if SHELL.fullmatch(command):
        for i in range(1, len(tokens) - 1):
            if SHELL_C_OPTION.fullmatch(tokens[i]):
                if line_invokes_inline(tokens[i + 1], depth + 1):
                    return True
        return False

    if command == "eval" or command.endswith("/eval"):
        return len(tokens) > 1 and line_invokes_inline(
            " ".join(tokens[1:]), depth + 1
        )

    return False


def line_invokes_inline(line: str, depth: int = 0) -> bool:
    if depth > 8:
        return False
    for tokens in split_segments(line):
        if segment_invokes_inline(tokens, depth):
            return True
    return False


def find_inline(text: str) -> list[str]:
    """Return the command lines that invoke Python inline."""
    hits = []
    for line in text.splitlines():
        if "run-py.sh" in line:
            continue
        if line_invokes_inline(line):
            hits.append(line.strip())
    return hits


def default_t3_db() -> Path:
    override = os.environ.get("T3_STATE_DB")
    if override:
        return Path(override).expanduser()
    return Path("~/.t3/userdata/statev2.sqlite").expanduser()


def connect(db: Path) -> sqlite3.Connection:
    if not db.is_file():
        raise SystemExit(f"check-inline-python: database not found: {db}")
    return sqlite3.connect(f"file:{db}?mode=ro", uri=True)


def resolve_t3_thread(db: sqlite3.Connection, value: str) -> str:
    row = db.execute(
        "select thread_id from orchestration_v2_projection_threads where thread_id = ?",
        (value,),
    ).fetchone()
    if row:
        return row[0]
    rows = db.execute(
        "select thread_id from orchestration_v2_projection_threads where thread_id like ?",
        (f"{value}%",),
    ).fetchall()
    if len(rows) == 1:
        return rows[0][0]
    if not rows:
        raise SystemExit(f"check-inline-python: no T3 thread matches {value!r}")
    raise SystemExit("check-inline-python: T3 thread id is ambiguous")


def list_t3_threads(db: sqlite3.Connection, limit: int = 20) -> None:
    rows = db.execute(
        """
        select thread_id, title, updated_at
        from orchestration_v2_projection_threads
        where deleted_at is null
        order by updated_at desc
        limit ?
        """,
        (limit,),
    ).fetchall()
    for thread_id, title, updated_at in rows:
        print(f"{thread_id}  {updated_at or ''}  {title or ''}")


def report_hits(label: str, hits: list[str], width: int) -> int:
    print(f"{label}: {len(hits)} inline python call(s)")
    for line in hits:
        preview = line if len(line) <= width else line[: width - 1] + "…"
        print(f"  {preview}")
    if hits:
        print("Use tools/bin/run-py.sh with a script file or stdin instead.")
        return 1
    return 0


def resolve_session(db: sqlite3.Connection, value: str) -> str:
    row = db.execute("select id from session_v2 where id = ?", (value,)).fetchone()
    if row:
        return row[0]
    rows = db.execute(
        "select id from session_v2 where id like ?", (f"{value}%",)
    ).fetchall()
    if len(rows) == 1:
        return rows[0][0]
    if not rows:
        raise SystemExit(f"check-inline-python: no session matches {value!r}")
    raise SystemExit("check-inline-python: session id is ambiguous")


def latest_session(db: sqlite3.Connection) -> str:
    row = db.execute(
        "select id from session_v2 order by time_created desc limit 1"
    ).fetchone()
    if not row:
        raise SystemExit("check-inline-python: no sessions in the database")
    return row[0]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", default=os.environ.get("OPENCODE_SESSION_ID"))
    parser.add_argument("--db", default=str(default_db()))
    parser.add_argument("--list", action="store_true", help="list recent sessions")
    parser.add_argument("--t3-thread", help="T3 thread id to check")
    parser.add_argument("--t3-db", default=str(default_t3_db()), help="T3 state database")
    parser.add_argument("--t3-list", action="store_true", help="list recent T3 threads")
    parser.add_argument("--limit", type=int, default=5000, help="maximum tool parts")
    parser.add_argument("--width", type=int, default=140, help="command preview width")
    args = parser.parse_args(argv)

    if args.t3_list:
        db = connect(Path(args.t3_db).expanduser())
        list_t3_threads(db)
        return 0
    if args.t3_thread:
        db = connect(Path(args.t3_db).expanduser())
        thread_id = resolve_t3_thread(db, args.t3_thread)
        rows = db.execute(
            """
            select payload_json
            from orchestration_v2_projection_turn_items
            where thread_id = ? and type = 'command_execution'
            order by ordinal
            limit ?
            """,
            (thread_id, args.limit),
        ).fetchall()
        hits = []
        for (payload_json,) in rows:
            try:
                payload = json.loads(payload_json)
            except (TypeError, json.JSONDecodeError):
                continue
            hits.extend(find_inline(str(payload.get("input") or "")))
        return report_hits(f"thread {thread_id}", hits, args.width)

    db = connect(Path(args.db).expanduser())
    if args.list:
        for session_id, title in db.execute(
            "select id, title from session_v2 order by time_created desc limit 20"
        ):
            print(f"{session_id}  {title or ''}")
        return 0
    if not args.session:
        args.session = latest_session(db)
    session_id = resolve_session(db, args.session)

    rows = db.execute(
        """
        select p.data
        from session_message m
        join session_part p on p.message_id = m.id
        where m.session_id = ? and p.type = 'tool'
        order by m.seq, p.ordinal
        limit ?
        """,
        (session_id, args.limit),
    ).fetchall()

    hits = []
    for (data,) in rows:
        try:
            part = json.loads(data)
        except (TypeError, json.JSONDecodeError):
            continue
        if part.get("name") != "shell":
            continue
        command = (part.get("state") or {}).get("input", {}).get("command") or ""
        hits.extend(find_inline(command))

    return report_hits(f"session {session_id}", hits, args.width)


if __name__ == "__main__":
    sys.exit(main())
