#!/usr/bin/env python3
"""Smoke-test the dockerized Outlook MCP server.

The `outlook` service in docker-compose.yml runs as a streamable-HTTP MCP
server on http://localhost:8001/mcp. This script acts as an MCP client and:

  1. opens the streamable-HTTP transport and runs the `initialize` handshake
  2. calls `tools/list` and checks every expected Outlook tool is exposed
  3. (with --call) invokes the read-only `outlook_list_mailboxes` tool

Steps 1-2 need nothing but the running container. Step 3 reaches Microsoft
Graph and needs a cached Outlook token — authenticate the container FIRST:

    docker compose run --rm --entrypoint python outlook \
        -c "from permit0_outlook_mcp.auth import get_token; get_token()"

Without a cached token, a tool call triggers an in-process device-code login.
FastMCP runs sync tools on the event loop, so that blocking login freezes the
WHOLE server until the code is entered or expires — recover with
`docker compose restart outlook`. So only pass --call once authenticated.

Requires the MCP SDK on the host:  pip install mcp

Usage:
    python scripts/test_outlook_mcp.py                # handshake + tools/list
    python scripts/test_outlook_mcp.py --call         # also call a live tool
    python scripts/test_outlook_mcp.py --url http://localhost:8001/mcp
"""
from __future__ import annotations

import argparse
import asyncio
import sys

try:
    from mcp import ClientSession
    from mcp.client.streamable_http import streamablehttp_client
except ImportError:
    sys.exit("error: MCP SDK not installed on the host. Run: pip install mcp")

# Tools declared in outlook-mcp/permit0_outlook_mcp/server.py.
EXPECTED_TOOLS = {
    "outlook_search",
    "outlook_read",
    "outlook_read_thread",
    "outlook_list_mailboxes",
    "outlook_draft",
    "outlook_send",
    "outlook_mark_read",
    "outlook_flag",
    "outlook_move",
    "outlook_archive",
    "outlook_mark_spam",
    "outlook_delete",
    "outlook_create_mailbox",
}

OK = "\033[32m✓\033[0m"
FAIL = "\033[31m✗\033[0m"
INFO = "\033[36m•\033[0m"


def _text(result) -> str:
    """Flatten a CallToolResult's content blocks into a string."""
    parts = []
    for block in result.content:
        parts.append(getattr(block, "text", None) or repr(block))
    return "\n".join(parts)


async def run(url: str, call_tool: bool, timeout: float) -> bool:
    print(f"{INFO} connecting to {url}")
    try:
        async with streamablehttp_client(url) as (read, write, _get_session_id):
            async with ClientSession(read, write) as session:
                # 1. handshake -------------------------------------------------
                init = await session.initialize()
                info = init.serverInfo
                print(f"{OK} initialized — server '{info.name}' v{info.version}, "
                      f"protocol {init.protocolVersion}")

                # 2. tools/list ------------------------------------------------
                listed = await session.list_tools()
                names = {t.name for t in listed.tools}
                print(f"{OK} tools/list returned {len(names)} tool(s)")

                missing = EXPECTED_TOOLS - names
                extra = names - EXPECTED_TOOLS
                for name in sorted(names):
                    print(f"    - {name}")
                if missing:
                    print(f"{FAIL} missing expected tool(s): {', '.join(sorted(missing))}")
                    return False
                if extra:
                    print(f"{INFO} note: unexpected tool(s) present: {', '.join(sorted(extra))}")
                print(f"{OK} all {len(EXPECTED_TOOLS)} expected Outlook tools present")

                # 3. optional live tool call -----------------------------------
                if call_tool:
                    print(f"{INFO} calling outlook_list_mailboxes (reaches MS Graph)")
                    print(f"{INFO} this assumes the container is already authenticated; "
                          "if not, it will freeze the server "
                          "(recover: docker compose restart outlook)")
                    try:
                        result = await asyncio.wait_for(
                            session.call_tool("outlook_list_mailboxes", {}),
                            timeout=timeout,
                        )
                    except asyncio.TimeoutError:
                        print(f"{FAIL} tool call timed out after {timeout:.0f}s — the "
                              "container is likely wedged on a device-code login; "
                              "run: docker compose restart outlook")
                        return False
                    body = _text(result)
                    if result.isError:
                        print(f"{FAIL} tool returned an error:\n{body}")
                        return False
                    preview = body if len(body) <= 600 else body[:600] + "…"
                    print(f"{OK} outlook_list_mailboxes succeeded:\n{preview}")

        return True
    except Exception as exc:  # noqa: BLE001 — top-level smoke-test reporting
        print(f"{FAIL} {type(exc).__name__}: {exc}")
        return False


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", default="http://localhost:8001/mcp",
                        help="MCP endpoint of the Outlook server (default: %(default)s)")
    parser.add_argument("--call", action="store_true",
                        help="also call the read-only outlook_list_mailboxes tool")
    parser.add_argument("--timeout", type=float, default=120.0,
                        help="seconds to wait for the --call tool result (default: %(default)s)")
    args = parser.parse_args()

    ok = asyncio.run(run(args.url, args.call, args.timeout))
    if ok:
        print(f"\n{OK} PASS")
        sys.exit(0)
    print(f"\n{FAIL} FAIL")
    sys.exit(1)


if __name__ == "__main__":
    main()
