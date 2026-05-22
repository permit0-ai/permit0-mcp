# permit0-outlook-mcp

MCP server that exposes Outlook tools (Microsoft Graph) to any MCP-compatible
client or agent framework, **each call gated by permit0** so policy is
enforced before any email is sent, moved, or deleted.

## Architecture

This is a **plain MCP server** — it does no policy evaluation itself. The
gate is the permit0 hook, which the MCP client runs before every tool call:

```
MCP client
   │
   │  1. permit0 hook intercepts the tool call
   ▼
permit0 hook  ──▶  POST /api/v1/check_action  ──▶  permit0 daemon
   │                                                (allow / deny / human)
   │  2. on allow, client dispatches the call over MCP/stdio
   ▼
permit0-outlook-mcp  ──HTTPS──▶  Microsoft Graph API
```

## Tools exposed

| Tool | permit0 norm action | Description |
|------|---------------------|-------------|
| `outlook_list` | _(read-only metadata, no check)_ | List recent inbox messages |
| `outlook_read` | `email.read` | Read full content of one message |
| `outlook_send` | `email.send` | Send an email immediately |
| `outlook_draft` | `email.draft` | Save as draft (does not send) |
| `outlook_move` | `email.move` | Move to a destination folder |
| `outlook_archive` | `email.archive` | Move to Archive |
| `outlook_mark_spam` | `email.mark_spam` | Move to Junk Email |
| `outlook_delete` | `email.delete` | Move to Deleted Items |
| `outlook_create_folder` | `email.create_folder` | Create a new mail folder |

## Setup

### 1. Make sure the permit0 daemon is running

```bash
cd /path/to/permit0
cargo run -p permit0-cli -- serve --ui --port 9090
```

### 2. Install this MCP server

```bash
# From the permit0-mcp repo root:
pip install -e outlook-mcp     # this server
```

### 3. Log in to Outlook once (creates token cache)

The MCP server runs as a subprocess of the MCP client, where interactive login
is clunky. Pre-populate the token cache by triggering the auth flow once:

```bash
python -c "from permit0_outlook_mcp.auth import get_token; get_token()"
```

Visit the Microsoft device-login URL it prints, sign in with your personal
Outlook account, approve `Mail.ReadWrite` + `Mail.Send`. Token caches to
`~/.permit0/outlook_token.json` and is reused by this MCP server.

### 4. Wire into your MCP client

Add to your MCP client's config (e.g. `~/.claude.json` or a project-local
`.mcp.json` for Claude Code, or the equivalent for your client):

```json
{
  "mcpServers": {
    "permit0-outlook": {
      "command": "permit0-outlook-mcp",
      "env": {
        "PERMIT0_URL": "http://localhost:9090"
      }
    }
  }
}
```

Restart your MCP client. The 9 tools above appear in its tool list.

## Try it

From an MCP client / agent:

> List the 5 most recent emails in my inbox and archive all promotional emails from last week.

The agent will call `outlook_list` (no permit0 check), then for each
candidate message, call `outlook_archive(message_id=...)`. Each archive call
hits permit0 — you'll see the decisions live in the dashboard at
http://localhost:9090/ui/ under the **Audit** tab.

> Send an email to bob@example.com with subject "test" and body "hi".

The agent calls `outlook_send(to=..., subject=..., body=...)`. permit0
evaluates `email.send` against its risk rule. A clean send → ALLOW. Embedding
something like `password is hunter2` in the body → DENY (the SDK raises
`permit0.Denied`, the MCP layer reports the block to the client).

## Combining with shadow mode

If you want to **observe** without enforcement while you tune the risk rules:

```bash
export PERMIT0_SHADOW=1   # for `permit0 hook` use
```

Note: this env var is read by the **`permit0 hook`** subcommand
(the pre-tool-call hook that MCP clients run before each tool call). The MCP
server itself enforces directly via `@permit0.guard` — there's no built-in
shadow flag yet. If you want shadow mode for MCP tools too, ask and we'll
add it.

## Configuration

| Variable | Default | Purpose |
|----------|---------|---------|
| `PERMIT0_URL` | `http://localhost:9090` | permit0 daemon URL |
| `MSGRAPH_CLIENT_ID` | Microsoft Graph PowerShell public client | Override with your own Azure App reg |

## What this is NOT

- **Not a security boundary by itself.** The agent could in principle bypass
  the MCP server and call Graph directly. permit0 + this MCP wrapper assume a
  cooperating client — they're a policy layer for well-behaved agents, not a
  sandbox. For adversarial settings you also need to control the Graph token's
  scopes via Azure App registration.
- **Not a full email client.** Only the 9 verbs above are exposed. Add more by
  copying an existing tool definition in `server.py`.
