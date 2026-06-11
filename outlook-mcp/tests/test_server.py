"""Unit tests for permit0_outlook_mcp.server — Outlook MCP tool functions."""
import json
from unittest.mock import patch

import pytest

from permit0_outlook_mcp import server as srv


def _mock_graph(return_value=None):
    """Return a patcher for the graph call() used by server tools."""
    return patch.object(srv, "graph", return_value=return_value or {})


# ── Search / Read ────────────────────────────────────────────


class TestOutlookSearch:
    def test_search_with_query(self):
        with _mock_graph({"value": [{"id": "1"}]}) as mock:
            result = json.loads(srv.outlook_search(query="meeting", top=5))

        call_args = mock.call_args
        path = call_args[0][1]
        assert call_args[0][0] == "GET"
        assert '$search="meeting"' in path
        assert "$top=5" in path
        assert result == {"value": [{"id": "1"}]}

    def test_search_without_query_uses_orderby(self):
        with _mock_graph({"value": []}) as mock:
            srv.outlook_search()

        path = mock.call_args[0][1]
        assert "$orderby=receivedDateTime desc" in path
        assert "$search" not in path

    def test_search_skip_with_no_query(self):
        with _mock_graph({"value": []}) as mock:
            srv.outlook_search(skip=10)

        path = mock.call_args[0][1]
        assert "$skip=10" in path

    def test_search_skip_ignored_with_query(self):
        with _mock_graph({"value": []}) as mock:
            srv.outlook_search(query="test", skip=10)

        path = mock.call_args[0][1]
        assert "$skip" not in path


class TestOutlookRead:
    def test_read_message(self):
        with _mock_graph({"id": "msg1", "subject": "Hi"}) as mock:
            result = json.loads(srv.outlook_read(message_id="msg1"))

        mock.assert_called_once_with("GET", "/me/messages/msg1")
        assert result["id"] == "msg1"


class TestOutlookReadThread:
    def test_read_thread(self):
        with _mock_graph({"value": []}) as mock:
            result = json.loads(srv.outlook_read_thread(thread_id="conv1"))

        path = mock.call_args[0][1]
        assert "conversationId eq 'conv1'" in path
        assert "$orderby=receivedDateTime asc" in path


class TestOutlookListMailboxes:
    def test_list_folders(self):
        with _mock_graph({"value": [{"id": "inbox"}]}) as mock:
            result = json.loads(srv.outlook_list_mailboxes())

        mock.assert_called_once_with("GET", "/me/mailFolders")


# ── Draft / Send ─────────────────────────────────────────────


class TestOutlookDraft:
    def test_create_new_draft(self):
        with _mock_graph({"id": "draft1"}) as mock:
            result = json.loads(
                srv.outlook_draft(to="a@x.com", subject="Hi", body="Hello")
            )

        call_args = mock.call_args
        assert call_args[0][0] == "POST"
        assert call_args[0][1] == "/me/messages"
        body = call_args[0][2]
        assert body["subject"] == "Hi"
        assert body["toRecipients"][0]["emailAddress"]["address"] == "a@x.com"
        assert result["id"] == "draft1"

    def test_update_existing_draft(self):
        with _mock_graph({"id": "draft1"}) as mock:
            srv.outlook_draft(draft_id="draft1", subject="Updated", body="new")

        call_args = mock.call_args
        assert call_args[0][0] == "PATCH"
        assert "/me/messages/draft1" in call_args[0][1]
        body = call_args[0][2]
        assert body["subject"] == "Updated"

    def test_reply_draft(self):
        with _mock_graph() as mock:
            mock.side_effect = [
                {"id": "reply1"},  # createReply
                {"id": "reply1"},  # PATCH update
            ]
            result = json.loads(
                srv.outlook_draft(
                    in_reply_to="msg1", subject="Re: Hi", body="reply"
                )
            )

        assert mock.call_count == 2
        first_call = mock.call_args_list[0]
        assert first_call[0][0] == "POST"
        assert "createReply" in first_call[0][1]

    def test_forward_draft(self):
        with _mock_graph() as mock:
            mock.side_effect = [
                {"id": "fwd1"},  # createForward
                {"id": "fwd1"},  # PATCH update
            ]
            srv.outlook_draft(
                forward_from="msg2", to="b@x.com", body="FYI"
            )

        first_call = mock.call_args_list[0]
        assert "createForward" in first_call[0][1]


class TestOutlookSend:
    def test_send_new_message(self):
        with _mock_graph({}) as mock:
            result = json.loads(
                srv.outlook_send(to="a@x.com", subject="Hi", body="Hello")
            )

        call_args = mock.call_args
        assert call_args[0][0] == "POST"
        assert call_args[0][1] == "/me/sendMail"
        assert result["sent"] is True

    def test_send_from_draft(self):
        with _mock_graph({}) as mock:
            result = json.loads(srv.outlook_send(from_draft_id="draft1"))

        mock.assert_called_once_with("POST", "/me/messages/draft1/send")
        assert result["sent"] is True
        assert result["from_draft"] == "draft1"

    def test_reply(self):
        with _mock_graph({}) as mock:
            result = json.loads(
                srv.outlook_send(in_reply_to="msg1", body="thanks")
            )

        call_args = mock.call_args
        assert call_args[0][0] == "POST"
        assert "/me/messages/msg1/reply" in call_args[0][1]
        assert result["replied_to"] == "msg1"

    def test_reply_all(self):
        with _mock_graph({}) as mock:
            result = json.loads(
                srv.outlook_send(in_reply_to="msg1", reply_all=True, body="noted")
            )

        call_args = mock.call_args
        assert "replyAll" in call_args[0][1]

    def test_forward(self):
        with _mock_graph({}) as mock:
            result = json.loads(
                srv.outlook_send(
                    forward_from="msg1", to="fwd@x.com", body="FYI"
                )
            )

        call_args = mock.call_args
        assert "forward" in call_args[0][1]
        assert result["forwarded_from"] == "msg1"


# ── Read state / Flag ────────────────────────────────────────


class TestOutlookMarkRead:
    def test_mark_as_read(self):
        with _mock_graph({"id": "msg1"}) as mock:
            srv.outlook_mark_read(message_id="msg1", read=True)

        mock.assert_called_once_with(
            "PATCH", "/me/messages/msg1", {"isRead": True}
        )

    def test_mark_as_unread(self):
        with _mock_graph({"id": "msg1"}) as mock:
            srv.outlook_mark_read(message_id="msg1", read=False)

        mock.assert_called_once_with(
            "PATCH", "/me/messages/msg1", {"isRead": False}
        )


class TestOutlookFlag:
    def test_flag_message(self):
        with _mock_graph({"id": "msg1"}) as mock:
            srv.outlook_flag(message_id="msg1", flagged=True)

        mock.assert_called_once_with(
            "PATCH", "/me/messages/msg1",
            {"flag": {"flagStatus": "flagged"}},
        )

    def test_unflag_message(self):
        with _mock_graph({"id": "msg1"}) as mock:
            srv.outlook_flag(message_id="msg1", flagged=False)

        mock.assert_called_once_with(
            "PATCH", "/me/messages/msg1",
            {"flag": {"flagStatus": "notFlagged"}},
        )


# ── Move / Archive / Mark Spam / Delete ──────────────────────


class TestOutlookMove:
    def test_move_to_folder(self):
        with _mock_graph({"id": "msg1"}) as mock:
            srv.outlook_move(message_id="msg1", destination="archive")

        mock.assert_called_once_with(
            "POST", "/me/messages/msg1/move",
            {"destinationId": "archive"},
        )


class TestOutlookArchive:
    def test_archive_message(self):
        with _mock_graph({"id": "msg1"}) as mock:
            srv.outlook_archive(message_id="msg1")

        mock.assert_called_once_with(
            "POST", "/me/messages/msg1/move",
            {"destinationId": "archive"},
        )


class TestOutlookMarkSpam:
    def test_mark_spam(self):
        with _mock_graph({"id": "msg1"}) as mock:
            srv.outlook_mark_spam(message_id="msg1")

        mock.assert_called_once_with(
            "POST", "/me/messages/msg1/move",
            {"destinationId": "junkemail"},
        )


class TestOutlookDelete:
    def test_delete_message(self):
        with _mock_graph({}) as mock:
            result = json.loads(srv.outlook_delete(message_id="msg1"))

        mock.assert_called_once_with("DELETE", "/me/messages/msg1")
        assert result["deleted"] is True
        assert result["message_id"] == "msg1"


# ── Mailbox management ───────────────────────────────────────


class TestOutlookCreateMailbox:
    def test_create_root_folder(self):
        with _mock_graph({"id": "folder1", "displayName": "MyFolder"}) as mock:
            result = json.loads(srv.outlook_create_mailbox(name="MyFolder"))

        mock.assert_called_once_with(
            "POST", "/me/mailFolders", {"displayName": "MyFolder"}
        )
        assert result["displayName"] == "MyFolder"

    def test_create_child_folder(self):
        with _mock_graph({"id": "folder2"}) as mock:
            srv.outlook_create_mailbox(name="Sub", parent_id="parent1")

        mock.assert_called_once_with(
            "POST", "/me/mailFolders/parent1/childFolders",
            {"displayName": "Sub"},
        )
