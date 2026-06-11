"""MCP server creation and transport helpers."""

from __future__ import annotations

import os

from mcp.server.fastmcp import FastMCP


def create_server(name: str) -> FastMCP:
    """Create a FastMCP server with host/port from the standard env vars."""
    return FastMCP(
        name,
        host=os.environ.get("MCP_HOST", "127.0.0.1"),
        port=int(os.environ.get("MCP_PORT", "8000")),
    )


def run_server(server: FastMCP) -> None:
    """Start *server* using ``MCP_TRANSPORT`` to select
    stdio / streamable-http / sse."""
    transport = os.environ.get("MCP_TRANSPORT", "stdio")
    if transport == "stdio":
        server.run()
    else:
        server.run(
            transport="streamable-http" if transport == "http" else transport
        )
