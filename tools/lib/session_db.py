"""Read-only OpenCode and T3 Code session database helpers.

Shared by tools/bin/session-log.py and tools/bin/check-inline-python.py so both
readers use the same lookup, LIKE escaping, timeout, and error handling.
"""
import os
import sqlite3
import sys
from pathlib import Path


def default_db() -> Path:
    override = os.environ.get("OPENCODE_DB")
    if override:
        return Path(override).expanduser()
    return Path("~/.local/share/opencode/opencode.db").expanduser()


def default_t3_db() -> Path:
    override = os.environ.get("T3_STATE_DB")
    if override:
        return Path(override).expanduser()
    return Path("~/.t3/userdata/statev2.sqlite").expanduser()


def fail(message: str, exit_code: int) -> None:
    print(message, file=sys.stderr)
    raise SystemExit(exit_code)


def connect(
    db: Path, program: str = "session-log", exit_code: int = 1
) -> sqlite3.Connection:
    if not db.is_file():
        fail(f"{program}: database not found: {db}", exit_code)
    return sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=5.0)


def _like_prefix(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"{escaped}%"


def resolve_id(
    db: sqlite3.Connection,
    table: str,
    column: str,
    value: str,
    label: str,
    program: str,
    list_flag: str = "",
    exit_code: int = 1,
) -> str:
    row = db.execute(
        f"select {column} from {table} where {column} = ?", (value,)
    ).fetchone()
    if row:
        return row[0]
    rows = db.execute(
        f"select {column} from {table} where {column} like ? escape '\\'",
        (_like_prefix(value),),
    ).fetchall()
    if len(rows) == 1:
        return rows[0][0]
    if not rows:
        hint = f"; try {list_flag}" if list_flag else ""
        fail(f"{program}: no {label} matches {value!r}{hint}", exit_code)
    fail(
        f"{program}: {label} id is ambiguous:\n  "
        + "\n  ".join(row[0] for row in rows[:10]),
        exit_code,
    )


def resolve_session(
    db: sqlite3.Connection,
    value: str,
    program: str = "session-log",
    list_flag: str = "--list",
    exit_code: int = 1,
) -> str:
    return resolve_id(
        db, "session_v2", "id", value, "session", program, list_flag, exit_code
    )


def latest_session(
    db: sqlite3.Connection, program: str = "session-log", exit_code: int = 1
) -> str:
    row = db.execute(
        "select id from session_v2 order by time_created desc limit 1"
    ).fetchone()
    if not row:
        fail(f"{program}: no sessions in the database", exit_code)
    return row[0]


def list_sessions(db: sqlite3.Connection, limit: int) -> None:
    rows = db.execute(
        "select id, title from session_v2 order by time_created desc limit ?", (limit,)
    ).fetchall()
    for session_id, title in rows:
        print(f"{session_id}  {title or ''}")


def resolve_t3_thread(
    db: sqlite3.Connection,
    value: str,
    program: str = "session-log",
    list_flag: str = "--t3-list",
    exit_code: int = 1,
) -> str:
    return resolve_id(
        db,
        "orchestration_v2_projection_threads",
        "thread_id",
        value,
        "T3 thread",
        program,
        list_flag,
        exit_code,
    )


def list_t3_threads(db: sqlite3.Connection, limit: int) -> None:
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
