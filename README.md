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

## Run with Docker

Each server ships a `Dockerfile`. The image defaults to **stdio** transport
(drop-in for Claude Code's `command`) and can switch to a long-lived
**HTTP** service via `MCP_TRANSPORT=http`.

```bash
# stdio — wire as an MCP `command` in Claude Code:
docker build -t permit0-gmail-mcp gmail-mcp
docker run --rm -i \
  -e PERMIT0_URL=http://host.docker.internal:9090 \
  -v permit0-state:/home/app/.permit0 \
  permit0-gmail-mcp
```

```jsonc
// ~/.claude.json → "mcpServers"
"permit0-gmail": {
  "command": "docker",
  "args": ["run", "--rm", "-i",
           "-e", "PERMIT0_URL=http://host.docker.internal:9090",
           "-v", "permit0-state:/home/app/.permit0",
           "permit0-gmail-mcp"]
}
```

Or run both as HTTP services:

```bash
docker compose up --build
# gmail   → http://localhost:8000/mcp
# outlook → http://localhost:8001/mcp
```

| Variable | Default | Purpose |
|----------|---------|---------|
| `MCP_TRANSPORT` | `stdio` | `stdio`, `http` (streamable-http), or `sse` |
| `MCP_HOST` | `0.0.0.0` (in image) | bind address for `http`/`sse` |
| `MCP_PORT` | `8000` | bind port for `http`/`sse` |
| `PERMIT0_URL` | `http://host.docker.internal:9090` | permit0 daemon URL |

OAuth state (the Gmail `gmail_credentials.json` / `gmail_token.json`, the
Outlook MSAL token cache) lives under `/home/app/.permit0` — mount a volume
there so it survives restarts. Do the first interactive login once (browser
for Gmail, device code for Outlook — `docker compose logs -f outlook` shows
the URL); see each server's `README.md`.
