# Outlook MCP server — supported functions

The `outlook-mcp` server wraps the Microsoft Graph API and exposes **13
tools**. It is a standard MCP server, usable by any MCP-compatible client or
agent framework — Claude Code, the OpenAI Agents SDK, LangChain, custom MCP
clients, and so on. Its sibling `gmail-mcp` exposes a parallel set with
matching names and behaviour — see [`GMAIL.md`](GMAIL.md).

Clients may present each tool under their own namespacing convention (Claude
Code, for example, exposes it as `mcp__permit0-outlook__outlook_search`).
This document uses the bare tool names.

## Install

### From source

From the repo root:

```bash
pip install -e outlook-mcp
```

This provides the `permit0-outlook-mcp` command used to launch the server.

### With Docker

```bash
docker build -t permit0-outlook-mcp -f outlook-mcp/Dockerfile .
```

See the repo [`README.md`](../README.md) for wiring the container into an MCP
client over stdio or running it as an HTTP service.

### First-time login (OAuth)

Outlook uses a Microsoft device-code flow — there is no credentials file to
set up. `get_token()` runs automatically on the first tool call and caches
the token to `~/.permit0/outlook_token.json`, or you can run it explicitly
ahead of time.

**From source:**

```bash
python -c "from permit0_outlook_mcp.auth import get_token; get_token()"
```

**With Docker:** the device-code flow has no localhost redirect, so it works
directly inside a one-off container:

```bash
# stdio setup — mount the volume your server uses:
docker run --rm -it \
  -v permit0-outlook-state:/home/app/.permit0 \
  --entrypoint python permit0-outlook-mcp \
  -c "from permit0_outlook_mcp.auth import get_token; get_token()"

# docker compose setup — `compose run` attaches the service's own volume:
docker compose run --rm --entrypoint python outlook \
  -c "from permit0_outlook_mcp.auth import get_token; get_token()"
```

It prints a `microsoft.com/devicelogin` URL and code — open the URL in any
browser, enter the code, and the token is cached into the volume. Mount the
same volume when you run the server. After the first login the token
refreshes silently.

## Function summary

13 functions. "Kind" is informational: read-only functions fetch data;
mutating functions change mailbox state.

| Tool | Kind | Description |
|------|------|-------------|
| `outlook_search` | read-only | Search messages |
| `outlook_read` | read-only | Read one message in full |
| `outlook_read_thread` | read-only | Read every message in a conversation |
| `outlook_list_mailboxes` | read-only | List mail folders |
| `outlook_draft` | mutating | Create or modify a draft |
| `outlook_send` | mutating | Send an email |
| `outlook_mark_read` | mutating | Mark read / unread |
| `outlook_flag` | mutating | Flag a message, or clear the flag |
| `outlook_move` | mutating | Move to another folder |
| `outlook_archive` | mutating | Archive (move to Archive) |
| `outlook_mark_spam` | mutating | Move to Junk Email |
| `outlook_delete` | mutating | Delete (recoverable — to Deleted Items) |
| `outlook_create_mailbox` | mutating | Create a mail folder |

## Function details

`=` shows the default; parameters with no default are required.

### outlook_search

`outlook_search(query="", top=10, skip=0)`

Search inbox messages. `query` is a Microsoft Graph `$search` string (empty =
most recent). `top` is the page size (max 1000). `skip` is the offset for
pagination.

Note: Microsoft Graph does **not** support `$skip` together with `$search`.
When `query` is provided, `skip` is ignored — page instead via the
`@odata.nextLink` URL in the previous response.

### outlook_read

`outlook_read(message_id)`

Read the full content of one message — subject, body, recipients, headers.

### outlook_read_thread

`outlook_read_thread(thread_id)`

Read every message in a conversation. `thread_id` is a Graph `conversationId`
(obtainable from `outlook_search`).

### outlook_list_mailboxes

`outlook_list_mailboxes()` — no parameters.

List all mail folders (inbox, archive, sent, custom folders, …) with ids and
message counts. Use the returned folder ids as the `destination` for
`outlook_move`.

### outlook_draft

`outlook_draft(to="", subject="", body="", draft_id="", in_reply_to="", forward_from="")`

Create or modify a draft. The mode is selected by which parameter you pass
(modes are mutually exclusive):

- *default* — new draft (provide `to` / `subject` / `body`)
- `draft_id` — modify an existing draft
- `in_reply_to` — reply draft to that message id
- `forward_from` — forward draft from that message id

### outlook_send

`outlook_send(to="", subject="", body="", in_reply_to="", reply_all=False, forward_from="", from_draft_id="")`

Send an email. Mode selected by parameter (mutually exclusive):

- *default* — send a new message (provide `to` / `subject` / `body`)
- `in_reply_to` (+ optional `reply_all`) — reply to a message
- `forward_from` (+ `to`) — forward a message
- `from_draft_id` — send an existing draft

### outlook_mark_read

`outlook_mark_read(message_id, read=True)`

`read=True` marks the message read, `read=False` marks it unread.

### outlook_flag

`outlook_flag(message_id, flagged=True)`

`flagged=True` flags the message, `flagged=False` clears the flag. Uses the
message `flag` property.

### outlook_move

`outlook_move(message_id, destination)`

Move a message to another mailbox. `destination` is a Graph folder id
(discover ids with `outlook_list_mailboxes`), or a well-known name: `inbox`,
`archive`, `junkemail`, `deleteditems`, `drafts`, `sentitems`.

### outlook_archive

`outlook_archive(message_id)`

Archive a message — moves it to the Archive folder.

### outlook_mark_spam

`outlook_mark_spam(message_id)`

Mark a message as spam — moves it to the Junk Email folder (also trains the
spam classifier).

### outlook_delete

`outlook_delete(message_id)`

Delete a message. **Recoverable** — Microsoft Graph moves it to Deleted Items
(recoverable until the user empties that folder). There is no permanent-delete
function.

### outlook_create_mailbox

`outlook_create_mailbox(name, parent_id="")`

Create a new mail folder. With `parent_id` it nests under that folder;
otherwise it is created at the mailbox root.

## Not supported

The server does not expose forwarding rules or delegate/shared-mailbox access
(e.g. `set_forwarding`, `add_delegate`). These are account-takeover vectors
and are deliberately left out.
