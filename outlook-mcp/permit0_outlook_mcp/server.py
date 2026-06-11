"""MCP server exposing Outlook (Microsoft Graph) tools over the Model
Context Protocol.

Usable by any MCP-compatible client or agent framework.

This is a **plain MCP server** — it does no permit0 evaluation itself.
All policy enforcement lives at the permit0 hook layer
(`permit0 hook`), which receives every tool invocation the MCP client makes
(including these MCP tools, prefixed `mcp__permit0-outlook__*`) and
evaluates them against `packs/email/risk_rules/`.

The hook strips the `mcp__<server>__` prefix before normalizing, so
`packs/email/normalizers/outlook_*.yaml` matches the bare tool names
declared here.

This server does NOT expose `set_forwarding` or `add_delegate` — those
are account-takeover vectors and an LLM agent has no legitimate need
for them. The corresponding norm actions still exist in the catalog so
any other code path that attempts them is caught by permit0.

Configuration:
    MSGRAPH_CLIENT_ID    — override the default public client id
"""
import json
import os

from mcp.server.fastmcp import FastMCP

from .graph import call as graph
from ._sanitize import escape_odata_search, escape_odata_string, safe_id

server = FastMCP(
    "permit0-outlook",
    host=os.environ.get("MCP_HOST", "127.0.0.1"),
    port=int(os.environ.get("MCP_PORT", "8000")),
)


# ── Search / Read ─────────────────────────────────────────────

@server.tool()
def outlook_search(query: str = "", top: int = 10, skip: int = 0) -> str:
    """Search inbox messages. ``query`` is a Microsoft Graph $search string
    (or empty for "most recent"). ``top`` is the page size (max 1000).
    ``skip`` is the offset for pagination (use top+skip to walk pages).
    Returns id, subject, from, receivedDateTime for each match. Use the
    returned ids with outlook_read / outlook_move / outlook_archive / etc.

    Note: Microsoft Graph does NOT support $skip when $search is used. When
    ``query`` is provided, ``skip`` is ignored and you must page using the
    ``@odata.nextLink`` URL returned in the previous response (not exposed
    by this wrapper)."""
    top = max(1, min(top, 1000))
    select = "$select=id,subject,from,receivedDateTime,isRead,conversationId"
    parts = [f"$top={top}", select]
    if query:
        parts.insert(0, f'$search="{escape_odata_search(query)}"')
    else:
        if skip > 0:
            parts.append(f"$skip={skip}")
        parts.append("$orderby=receivedDateTime desc")
    path = "/me/messages?" + "&".join(parts)
    return json.dumps(graph("GET", path), indent=2, ensure_ascii=False)


@server.tool()
def outlook_read(message_id: str) -> str:
    """Read full content (subject, body, recipients, headers) of one message
    by id."""
    safe_id(message_id, "message_id")
    return json.dumps(graph("GET", f"/me/messages/{message_id}"), indent=2, ensure_ascii=False)


@server.tool()
def outlook_read_thread(thread_id: str) -> str:
    """Read all messages in a conversation. ``thread_id`` is a
    conversationId (you can get one via outlook_search → conversationId)."""
    safe_id(thread_id, "thread_id")
    path = (
        f"/me/messages?$filter=conversationId eq '{escape_odata_string(thread_id)}'"
        "&$select=id,subject,from,receivedDateTime,body,isRead"
        "&$orderby=receivedDateTime asc"
    )
    return json.dumps(graph("GET", path), indent=2, ensure_ascii=False)


@server.tool()
def outlook_list_mailboxes() -> str:
    """List all mail folders (inbox, archive, sent, custom folders, …)
    with ids and message counts. Use folder ids with outlook_move."""
    return json.dumps(graph("GET", "/me/mailFolders"), indent=2, ensure_ascii=False)


# ── Draft / Send ──────────────────────────────────────────────

@server.tool()
def outlook_draft(
    to: str = "",
    subject: str = "",
    body: str = "",
    draft_id: str = "",
    in_reply_to: str = "",
    forward_from: str = "",
) -> str:
    """Create or modify a draft. Modes (mutually exclusive):
    - default: create a new draft (provide to/subject/body)
    - draft_id: modify an existing draft
    - in_reply_to: create a reply draft to the given message id
    - forward_from: create a forward draft from the given message id
    """
    if draft_id:
        safe_id(draft_id, "draft_id")
        body_obj = {}
        if to:
            body_obj["toRecipients"] = [{"emailAddress": {"address": to}}]
        if subject:
            body_obj["subject"] = subject
        if body:
            body_obj["body"] = {"content": body, "contentType": "Text"}
        result = graph("PATCH", f"/me/messages/{draft_id}", body_obj)
    elif in_reply_to:
        safe_id(in_reply_to, "in_reply_to")
        result = graph("POST", f"/me/messages/{in_reply_to}/createReply")
        if subject or body:
            update = {}
            if subject:
                update["subject"] = subject
            if body:
                update["body"] = {"content": body, "contentType": "Text"}
            result = graph("PATCH", f"/me/messages/{result['id']}", update)
    elif forward_from:
        safe_id(forward_from, "forward_from")
        result = graph("POST", f"/me/messages/{forward_from}/createForward")
        if to:
            update = {"toRecipients": [{"emailAddress": {"address": to}}]}
            if body:
                update["body"] = {"content": body, "contentType": "Text"}
            result = graph("PATCH", f"/me/messages/{result['id']}", update)
    else:
        msg = {
            "subject": subject,
            "body": {"content": body, "contentType": "Text"},
        }
        if to:
            msg["toRecipients"] = [{"emailAddress": {"address": to}}]
        result = graph("POST", "/me/messages", msg)
    return json.dumps(result, indent=2, ensure_ascii=False)


@server.tool()
def outlook_send(
    to: str = "",
    subject: str = "",
    body: str = "",
    in_reply_to: str = "",
    reply_all: bool = False,
    forward_from: str = "",
    from_draft_id: str = "",
) -> str:
    """Send email. Modes (mutually exclusive):
    - default: send a new message (provide to/subject/body)
    - in_reply_to (+ optional reply_all): reply to a message
    - forward_from (+ to): forward a message to a new recipient
    - from_draft_id: send an existing draft
    """
    if from_draft_id:
        safe_id(from_draft_id, "from_draft_id")
        graph("POST", f"/me/messages/{from_draft_id}/send")
        return json.dumps({"sent": True, "from_draft": from_draft_id}, indent=2, ensure_ascii=False)

    if in_reply_to:
        safe_id(in_reply_to, "in_reply_to")
        endpoint = "replyAll" if reply_all else "reply"
        payload = {}
        if body:
            payload["comment"] = body
        graph("POST", f"/me/messages/{in_reply_to}/{endpoint}", payload)
        return json.dumps({"sent": True, "replied_to": in_reply_to}, indent=2, ensure_ascii=False)

    if forward_from:
        safe_id(forward_from, "forward_from")
        payload = {"toRecipients": [{"emailAddress": {"address": to}}]}
        if body:
            payload["comment"] = body
        graph("POST", f"/me/messages/{forward_from}/forward", payload)
        return json.dumps({"sent": True, "forwarded_from": forward_from}, indent=2, ensure_ascii=False)

    msg = {
        "message": {
            "toRecipients": [{"emailAddress": {"address": to}}],
            "subject": subject,
            "body": {"content": body, "contentType": "Text"},
        },
        "saveToSentItems": True,
    }
    graph("POST", "/me/sendMail", msg)
    return json.dumps({"sent": True, "to": to}, indent=2, ensure_ascii=False)


# ── Read state / Flag ─────────────────────────────────────────

@server.tool()
def outlook_mark_read(message_id: str, read: bool = True) -> str:
    """Mark a message as read (read=True) or unread (read=False)."""
    safe_id(message_id, "message_id")
    return json.dumps(
        graph("PATCH", f"/me/messages/{message_id}", {"isRead": read}),
        indent=2,
        ensure_ascii=False,
    )


@server.tool()
def outlook_flag(message_id: str, flagged: bool = True) -> str:
    """Flag (star) a message (flagged=True) or clear the flag (flagged=False)."""
    safe_id(message_id, "message_id")
    status = "flagged" if flagged else "notFlagged"
    return json.dumps(
        graph("PATCH", f"/me/messages/{message_id}", {"flag": {"flagStatus": status}}),
        indent=2,
        ensure_ascii=False,
    )


# ── Move / Archive / Mark Spam / Delete ───────────────────────

@server.tool()
def outlook_move(message_id: str, destination: str) -> str:
    """Move a message to ``destination`` mailbox. ``destination`` can be a
    Graph folder id, or one of the well-known names: 'inbox', 'archive',
    'junkemail', 'deleteditems', 'drafts', 'sentitems'."""
    safe_id(message_id, "message_id")
    return json.dumps(
        graph("POST", f"/me/messages/{message_id}/move", {"destinationId": destination}),
        indent=2,
        ensure_ascii=False,
    )


@server.tool()
def outlook_archive(message_id: str) -> str:
    """Move a message to the Archive mailbox."""
    safe_id(message_id, "message_id")
    return json.dumps(
        graph("POST", f"/me/messages/{message_id}/move", {"destinationId": "archive"}),
        indent=2,
        ensure_ascii=False,
    )


@server.tool()
def outlook_mark_spam(message_id: str) -> str:
    """Move a message to the Junk Email mailbox (trains the spam classifier)."""
    safe_id(message_id, "message_id")
    return json.dumps(
        graph("POST", f"/me/messages/{message_id}/move", {"destinationId": "junkemail"}),
        indent=2,
        ensure_ascii=False,
    )


@server.tool()
def outlook_delete(message_id: str) -> str:
    """Delete a message. Microsoft Graph moves it to Deleted Items
    (recoverable until the user empties that folder)."""
    safe_id(message_id, "message_id")
    graph("DELETE", f"/me/messages/{message_id}")
    return json.dumps({"deleted": True, "message_id": message_id})


# ── Mailbox management ────────────────────────────────────────

@server.tool()
def outlook_create_mailbox(name: str, parent_id: str = "") -> str:
    """Create a new mail folder. If ``parent_id`` is given, create as a
    child of that folder; otherwise create at the mailbox root."""
    if parent_id:
        safe_id(parent_id, "parent_id")
        path = f"/me/mailFolders/{parent_id}/childFolders"
    else:
        path = "/me/mailFolders"
    return json.dumps(graph("POST", path, {"displayName": name}), indent=2, ensure_ascii=False)


def main() -> None:
    # MCP_TRANSPORT: "stdio" (default, run as an MCP client subprocess),
    # "http" (streamable-http — long-lived service, e.g. in Docker), or "sse".
    transport = os.environ.get("MCP_TRANSPORT", "stdio")
    if transport == "stdio":
        server.run()
    else:
        server.run(transport="streamable-http" if transport == "http" else transport)


if __name__ == "__main__":
    main()
