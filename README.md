# permit0-mcp

MCP servers that expose third-party tools to Claude Code (and other MCP
clients), each call gated by [permit0](https://github.com/permit0-ai/permit0).
The servers do no policy evaluation themselves — enforcement happens at the
permit0 PreToolUse hook / daemon. These are plain MCP wrappers whose tool
names normalize cleanly into the permit0 `email.*` action vocabulary.

| Server | Package | Tools |
|--------|---------|-------|
| [`gmail-mcp/`](gmail-mcp/) | `permit0-gmail-mcp` | 13 `gmail_*` tools (Gmail API v1) |
| [`outlook-mcp/`](outlook-mcp/) | `permit0-outlook-mcp` | 13 `outlook_*` tools (Microsoft Graph) |

Both lower to the same `email.*` norm actions, so one permit0 risk rule
covers every backend.

## Install

```bash
pip install -e gmail-mcp      # or outlook-mcp
```

See each server's `README.md` for OAuth setup and Claude Code wiring.
