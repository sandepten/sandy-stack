#!/usr/bin/env python3
"""Minimal Streamable HTTP client for the TickTick MCP server."""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_URL = "https://mcp.ticktick.com"
DEFAULT_TOKEN_FILE = "~/.config/ticktick-mcp/token"
PROTOCOL_VERSION = "2025-03-26"


def load_token() -> str:
    env_token = os.environ.get("TICKTICK_TOKEN", "").strip()
    if env_token:
        return env_token

    token_path = Path(
        os.environ.get("TICKTICK_TOKEN_FILE", DEFAULT_TOKEN_FILE)
    ).expanduser()
    if token_path.is_file():
        token = token_path.read_text(encoding="utf-8").strip()
        if token:
            return token

    sys.stderr.write(
        "Missing TickTick API token. Set TICKTICK_TOKEN, set TICKTICK_TOKEN_FILE, "
        f"or save your token to {token_path} (mode 0600).\n"
        "Generate one in the TickTick web app under Settings > Account & Security > API Token.\n"
    )
    sys.exit(2)


def parse_sse_json(body: str) -> dict[str, Any]:
    last_payload: dict[str, Any] | None = None
    data_lines: list[str] = []
    for raw_line in body.splitlines():
        line = raw_line.rstrip("\r")
        if line.startswith("data:"):
            data_lines.append(line[5:].lstrip())
        elif not line and data_lines:
            chunk = "\n".join(data_lines)
            data_lines.clear()
            if chunk and chunk != "[DONE]":
                last_payload = json.loads(chunk)
    if data_lines:
        chunk = "\n".join(data_lines)
        if chunk and chunk != "[DONE]":
            last_payload = json.loads(chunk)
    if last_payload is None:
        raise ValueError("No JSON-RPC payload found in SSE response")
    return last_payload


def rpc_call(
    method: str,
    params: dict[str, Any] | None,
    *,
    url: str,
    token: str,
    timeout: int,
) -> dict[str, Any]:
    payload: dict[str, Any] = {"jsonrpc": "2.0", "id": 1, "method": method}
    if params is not None:
        payload["params"] = params

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            content_type = resp.headers.get("Content-Type", "").lower()
            raw = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace").strip()
        hint = ""
        if exc.code in (401, 403):
            hint = " (check or regenerate your TickTick API token)"
        sys.stderr.write(f"HTTP {exc.code} {exc.reason}{hint}\n")
        if detail:
            sys.stderr.write(f"{detail[:1000]}\n")
        sys.exit(1)
    except urllib.error.URLError as exc:
        sys.stderr.write(f"Network error contacting {url}: {exc.reason}\n")
        sys.exit(1)

    if "text/event-stream" in content_type:
        data = parse_sse_json(raw)
    else:
        data = json.loads(raw)

    if "error" in data and data["error"] is not None:
        sys.stderr.write(json.dumps(data["error"], indent=2, ensure_ascii=False) + "\n")
        sys.exit(1)
    return data.get("result", {})


def emit_tool_result(result: dict[str, Any]) -> None:
    is_error = bool(result.get("isError"))
    items = result.get("content", [])
    if not items:
        if is_error:
            sys.stderr.write("Tool call failed with empty content.\n")
            sys.exit(1)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return

    text_items = [
        item.get("text", "")
        for item in items
        if isinstance(item, dict) and item.get("type") == "text"
    ]
    if len(text_items) != len(items):
        stream = sys.stderr if is_error else sys.stdout
        stream.write(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
        if is_error:
            sys.exit(1)
        return

    if is_error:
        sys.stderr.write("\n".join(text_items).rstrip() + "\n")
        sys.exit(1)

    parsed: list[Any] = []
    all_json = True
    for text in text_items:
        try:
            parsed.append(json.loads(text))
        except json.JSONDecodeError:
            all_json = False
            break

    if all_json:
        out: Any = parsed[0] if len(parsed) == 1 else parsed
        print(json.dumps(out, indent=2, ensure_ascii=False))
    else:
        print("\n".join(text_items))


def parse_json_arg(raw_arg: str | None) -> dict[str, Any]:
    if raw_arg is None:
        return {}
    raw = sys.stdin.read() if raw_arg == "-" else raw_arg
    raw = raw.strip()
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        sys.stderr.write(f"Invalid JSON arguments: {exc}\n")
        sys.exit(2)
    if not isinstance(value, dict):
        sys.stderr.write("Tool arguments must be a JSON object.\n")
        sys.exit(2)
    return value


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Call TickTick MCP tools over Streamable HTTP."
    )
    parser.add_argument(
        "--url",
        default=os.environ.get("TICKTICK_MCP_URL", DEFAULT_URL),
        help=f"MCP endpoint URL (default: {DEFAULT_URL})",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=25,
        help="Request timeout in seconds (default: 25)",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("ping", help="Run MCP initialize and print server info")

    p_tools = sub.add_parser("tools", help="List available MCP tools")
    p_tools.add_argument("--json", action="store_true", help="Print raw JSON tool list")

    p_schema = sub.add_parser("schema", help="Print inputSchema for a tool")
    p_schema.add_argument("tool_name")

    p_details = sub.add_parser(
        "details", help="Fetch full documentation for a tool via get_tool_details"
    )
    p_details.add_argument("tool_name")

    p_call = sub.add_parser("call", help="Call a TickTick MCP tool")
    p_call.add_argument("tool_name")
    p_call.add_argument(
        "args",
        nargs="?",
        default=None,
        help="JSON object string, or '-' to read JSON from stdin",
    )

    args = parser.parse_args()
    token = load_token()

    if args.cmd == "ping":
        result = rpc_call(
            "initialize",
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "sandy-stack-ticktick", "version": "1.0.0"},
            },
            url=args.url,
            token=token,
            timeout=args.timeout,
        )
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return

    if args.cmd == "tools":
        result = rpc_call("tools/list", {}, url=args.url, token=token, timeout=args.timeout)
        tools = result.get("tools", [])
        if args.json:
            print(json.dumps(tools, indent=2, ensure_ascii=False))
        else:
            for tool in tools:
                desc = (tool.get("description") or "").splitlines()
                first = desc[0] if desc else ""
                print(f"{tool['name']}: {first}")
        return

    if args.cmd == "schema":
        result = rpc_call("tools/list", {}, url=args.url, token=token, timeout=args.timeout)
        for tool in result.get("tools", []):
            if tool.get("name") == args.tool_name:
                print(json.dumps(tool, indent=2, ensure_ascii=False))
                return
        sys.stderr.write(f"Unknown tool: {args.tool_name}\n")
        sys.exit(1)

    if args.cmd == "details":
        result = rpc_call(
            "tools/call",
            {"name": "get_tool_details", "arguments": {"tool_name": args.tool_name}},
            url=args.url,
            token=token,
            timeout=args.timeout,
        )
        emit_tool_result(result)
        return

    if args.cmd == "call":
        tool_args = parse_json_arg(args.args)
        result = rpc_call(
            "tools/call",
            {"name": args.tool_name, "arguments": tool_args},
            url=args.url,
            token=token,
            timeout=args.timeout,
        )
        emit_tool_result(result)


if __name__ == "__main__":
    main()
