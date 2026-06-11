# Gmail MCP server — supported functions

The `gmail-mcp` server wraps the Gmail API v1 and exposes **13 tools**. It is
a standard MCP server, usable by any MCP-compatible client or agent framework
— Claude Code, the OpenAI Agents SDK, LangChain, custom MCP clients, and so
on. Its sibling `outlook-mcp` exposes a parallel set with matching names and
behaviour — see [`OUTLOOK.md`](OUTLOOK.md).

Clients may present each tool under their own namespacing convention (Claude
Code, for example, exposes it as `mcp__permit0-gmail__gmail_search`). This
document uses the bare tool names.

## Install

### From source

From the repo root:

```bash
pip install -e gmail-mcp
```

This provides the `permit0-gmail-mcp` command used to launch the server.

### With Docker

```bash
docker build -t permit0-gmail-mcp -f gmail-mcp/Dockerfile .
```

See the repo [`README.md`](../README.md) for wiring the container into an MCP
client over stdio or running it as an HTTP service.

### First-time login (OAuth)

#### 1. Get OAuth credentials from Google

Unlike Outlook (which uses a shared public client), Gmail has no public
client — you must register your own OAuth app. It takes about 5 minutes:

1. Go to the [Google Cloud Console](https://console.cloud.google.com/).
2. Create a new project, or select an existing one.
3. **APIs & Services → Library** → search for **Gmail API** → **Enable**.
4. **APIs & Services → OAuth consent screen** → set it up. **External** user
   type is fine for personal use; add your own Google address as a test user.
5. **APIs & Services → Credentials → Create credentials → OAuth client ID**
   → **Application type: Desktop app**.
6. Download the client JSON and save it as
   `~/.permit0/gmail_credentials.json` (or save it elsewhere and point the
   `GMAIL_CREDENTIALS` environment variable at it).

This file identifies your OAuth app; it is read on first login to mint the
access token and is not needed afterward (see the note at the end).

#### 2. Run the login

`get_token()` runs automatically on the first tool call — opening a browser
for Google consent and caching the token to `~/.permit0/gmail_token.json` —
or you can run it explicitly ahead of time.

**From source:**

```bash
python -c "from permit0_gmail_mcp.auth import get_token; print(bool(get_token()))"
```

**With Docker:** the login opens a redirect listener on a random local port,
so on Linux pass `--network host` so the browser redirect reaches the
container:

```bash
docker run --rm -it --network host \
  -v "$HOME/.permit0/gmail_credentials.json:/creds.json:ro" \
  -e GMAIL_CREDENTIALS=/creds.json \
  -v permit0-gmail-state:/home/app/.permit0 \
  --entrypoint python permit0-gmail-mcp \
  -c "from permit0_gmail_mcp.auth import get_token; print(bool(get_token()))"
```

Paste the printed URL into a browser on the same machine and approve. The
token is written to the `permit0-gmail-state` volume — mount that same volume
when you run the server.

On Docker Desktop (macOS / Windows) `--network host` has no effect; instead
run the login from source as above, then copy the token into the volume (the
container runs as uid 10001):

```bash
docker run --rm -v permit0-gmail-state:/v -v "$HOME/.permit0:/src:ro" \
  python:3.12-slim \
  sh -c "cp /src/gmail_credentials.json /src/gmail_token.json /v/ && chown -R 10001:10001 /v"
```

After the first login the token refreshes silently; neither
`gmail_credentials.json` nor `--network host` is needed for normal runs. If
you run the server with `docker compose`, substitute its volume name
(`permit0-mcp_gmail-state`) for `permit0-gmail-state` above.

## Function summary

13 functions. "Kind" is informational: read-only functions fetch data;
mutating functions change mailbox state.

| Tool | Kind | Description |
|------|------|-------------|
| `gmail_search` | read-only | Search messages |
| `gmail_read` | read-only | Read one message in full |
| `gmail_read_thread` | read-only | Read every message in a thread |
| `gmail_list_mailboxes` | read-only | List labels (Gmail's mailboxes) |
| `gmail_draft` | mutating | Create or modify a draft |
| `gmail_send` | mutating | Send an email |
| `gmail_mark_read` | mutating | Mark read / unread |
| `gmail_flag` | mutating | Star a message, or unstar it |
| `gmail_move` | mutating | Move to another label |
| `gmail_archive` | mutating | Archive (remove from inbox) |
| `gmail_mark_spam` | mutating | Mark as spam |
| `gmail_delete` | mutating | Delete (recoverable — to Trash) |
| `gmail_create_mailbox` | mutating | Create a label |

## Function details

`=` shows the default; parameters with no default are required.

### gmail_search

`gmail_search(query="", top=10, page_token="")`

Search Gmail messages. `query` uses
[Gmail search syntax](https://support.google.com/mail/answer/7190)
(e.g. `from:alice subject:meeting newer_than:7d`). `top` is the page size.
The response carries a `nextPageToken` when more results exist; pass it back
as `page_token` for the next page.

### gmail_read

`gmail_read(message_id)`

Read the full content of one message — subject, body, headers, labels.

### gmail_read_thread

`gmail_read_thread(thread_id)`

Read every message in a thread. `thread_id` is a Gmail `threadId` (Gmail has
a native thread concept).

### gmail_list_mailboxes

`gmail_list_mailboxes()` — no parameters.

List all Gmail labels (system + user). Labels are Gmail's equivalent of
mailboxes / folders. Use the returned label ids as the `destination` for
`gmail_move`.

### gmail_draft

`gmail_draft(to="", subject="", body="", draft_id="", in_reply_to="", forward_from="", cc="", bcc="")`

Create or modify a draft. The mode is selected by which parameter you pass
(modes are mutually exclusive):

- *default* — new draft (provide `to` / `subject` / `body`)
- `draft_id` — modify an existing draft
- `in_reply_to` — reply draft to that message id
- `forward_from` — forward draft from that message id

### gmail_send

`gmail_send(to="", subject="", body="", in_reply_to="", reply_all=False, forward_from="", from_draft_id="", cc="", bcc="")`

Send an email. Mode selected by parameter (mutually exclusive):

- *default* — send a new message (provide `to` / `subject` / `body`)
- `in_reply_to` (+ optional `reply_all`) — reply to a message
- `forward_from` (+ `to`) — forward a message
- `from_draft_id` — send an existing draft

### gmail_mark_read

`gmail_mark_read(message_id, read=True)`

`read=True` marks the message read, `read=False` marks it unread. Implemented
by removing/adding the `UNREAD` label.

### gmail_flag

`gmail_flag(message_id, flagged=True)`

`flagged=True` stars the message, `flagged=False` unstars it. Gmail uses the
`STARRED` label for stars.

### gmail_move

`gmail_move(message_id, destination)`

Move a message to another mailbox. `destination` is a label id (discover ids
with `gmail_list_mailboxes`), or a well-known id: `INBOX`, `STARRED`, `SPAM`,
`TRASH`, `IMPORTANT`, `UNREAD`. Adds the destination label and removes
`INBOX`.

### gmail_archive

`gmail_archive(message_id)`

Archive a message — removes the `INBOX` label, so the message leaves the inbox
view but stays in "All Mail".

### gmail_mark_spam

`gmail_mark_spam(message_id)`

Mark a message as spam — adds the `SPAM` label and removes `INBOX`.

### gmail_delete

`gmail_delete(message_id)`

Delete a message. **Recoverable** — moves the message to Trash. There is no
permanent-delete function.

### gmail_create_mailbox

`gmail_create_mailbox(name)`

Create a new Gmail label (Gmail's mailbox equivalent), visible in the sidebar.

## Not supported

The server does not expose forwarding rules or delegate/shared-mailbox access
(e.g. `set_forwarding`, `add_delegate`). These are account-takeover vectors
and are deliberately left out.
