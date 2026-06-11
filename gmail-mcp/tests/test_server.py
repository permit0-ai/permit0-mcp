"""Unit tests for permit0_gmail_mcp.server — Gmail MCP tool functions."""
import json
from unittest.mock import patch, MagicMock

import pytest

from permit0_gmail_mcp import server as srv


def _mock_gmail(return_value=None):
    """Return a patcher for the gmail call() used by server tools."""
    return patch.object(srv, "gmail", return_value=return_value or {})


# ── Search / Read ────────────────────────────────────────────


class TestGmailSearch:
    def test_basic_search(self):
        with _mock_gmail({"messages": [{"id": "1"}]}) as mock:
            result = json.loads(srv.gmail_search(query="from:alice", top=5))

        mock.assert_called_once_with(
            "GET", "/messages", params={"maxResults": 5, "q": "from:alice"}
        )
        assert result == {"messages": [{"id": "1"}]}

    def test_defaults_no_query_no_page_token(self):
        with _mock_gmail({"messages": []}) as mock:
            srv.gmail_search()

        mock.assert_called_once_with(
            "GET", "/messages", params={"maxResults": 10}
        )

    def test_pagination(self):
        with _mock_gmail({"messages": []}) as mock:
            srv.gmail_search(page_token="tok_next")

        args = mock.call_args
        assert args[1]["params"]["pageToken"] == "tok_next"


class TestGmailRead:
    def test_read_message(self):
        with _mock_gmail({"id": "msg1", "snippet": "hello"}) as mock:
            result = json.loads(srv.gmail_read(message_id="msg1"))

        mock.assert_called_once_with(
            "GET", "/messages/msg1", params={"format": "full"}
        )
        assert result["id"] == "msg1"


class TestGmailReadThread:
    def test_read_thread(self):
        with _mock_gmail({"id": "t1", "messages": []}) as mock:
            result = json.loads(srv.gmail_read_thread(thread_id="t1"))

        mock.assert_called_once_with(
            "GET", "/threads/t1", params={"format": "full"}
        )


class TestGmailListMailboxes:
    def test_list_labels(self):
        with _mock_gmail({"labels": [{"id": "INBOX"}]}) as mock:
            result = json.loads(srv.gmail_list_mailboxes())

        mock.assert_called_once_with("GET", "/labels")
        assert "labels" in result


# ── Draft / Send ─────────────────────────────────────────────


class TestGmailDraft:
    @patch.object(srv, "build_raw", return_value="base64raw")
    def test_create_new_draft(self, mock_raw):
        with _mock_gmail({"id": "draft1"}) as mock:
            result = json.loads(
                srv.gmail_draft(to="a@x.com", subject="Hi", body="Hello")
            )

        mock_raw.assert_called_once_with(
            to="a@x.com", cc="", bcc="", subject="Hi", body="Hello",
            in_reply_to="", references="",
        )
        mock.assert_called_once_with(
            "POST", "/drafts", body={"message": {"raw": "base64raw"}}
        )
        assert result["id"] == "draft1"

    @patch.object(srv, "build_raw", return_value="base64raw")
    def test_update_existing_draft(self, mock_raw):
        with _mock_gmail({"id": "draft1"}) as mock:
            srv.gmail_draft(draft_id="draft1", subject="Updated", body="new")

        mock.assert_called_once_with(
            "PUT", "/drafts/draft1",
            body={"message": {"raw": "base64raw"}},
        )

    @patch.object(srv, "build_raw", return_value="base64raw")
    def test_reply_draft_fetches_original(self, mock_raw):
        orig = {
            "threadId": "t1",
            "payload": {
                "headers": [
                    {"name": "Message-ID", "value": "<orig@x.com>"},
                    {"name": "Subject", "value": "Topic"},
                ]
            },
        }
        with _mock_gmail() as mock:
            mock.side_effect = [orig, {"id": "draft2"}]
            result = json.loads(srv.gmail_draft(in_reply_to="msg1", body="reply"))

        # First call fetches original, second creates draft
        assert mock.call_count == 2
        assert result["id"] == "draft2"

    @patch.object(srv, "build_raw", return_value="base64raw")
    def test_forward_draft(self, mock_raw):
        orig = {"threadId": "t2"}
        with _mock_gmail() as mock:
            mock.side_effect = [orig, {"id": "draft3"}]
            srv.gmail_draft(forward_from="msg2", to="b@x.com", subject="Fwd", body="see below")

        assert mock.call_count == 2


class TestGmailSend:
    @patch.object(srv, "build_raw", return_value="base64raw")
    def test_send_new_message(self, mock_raw):
        with _mock_gmail({"id": "sent1", "threadId": "t1"}) as mock:
            result = json.loads(
                srv.gmail_send(to="a@x.com", subject="Hi", body="Hello")
            )

        mock.assert_called_once_with(
            "POST", "/messages/send", body={"raw": "base64raw"}
        )
        assert result["sent"] is True

    def test_send_from_draft(self):
        with _mock_gmail({}) as mock:
            result = json.loads(srv.gmail_send(from_draft_id="draft1"))

        mock.assert_called_once_with(
            "POST", "/drafts/send", body={"id": "draft1"}
        )
        assert result["sent"] is True
        assert result["from_draft"] == "draft1"

    @patch.object(srv, "build_raw", return_value="base64raw")
    def test_reply(self, mock_raw):
        orig = {
            "threadId": "t1",
            "payload": {
                "headers": [
                    {"name": "Message-ID", "value": "<orig@x.com>"},
                    {"name": "Subject", "value": "Topic"},
                    {"name": "From", "value": "sender@x.com"},
                    {"name": "To", "value": "me@x.com"},
                    {"name": "Cc", "value": "cc@x.com"},
                ]
            },
        }
        with _mock_gmail() as mock:
            mock.side_effect = [orig, {"id": "sent2", "threadId": "t1"}]
            result = json.loads(
                srv.gmail_send(in_reply_to="msg1", body="thanks")
            )

        assert result["sent"] is True

    @patch.object(srv, "build_raw", return_value="base64raw")
    def test_reply_all(self, mock_raw):
        orig = {
            "threadId": "t1",
            "payload": {
                "headers": [
                    {"name": "Message-ID", "value": "<orig@x.com>"},
                    {"name": "Subject", "value": "Topic"},
                    {"name": "From", "value": "sender@x.com"},
                    {"name": "To", "value": "me@x.com"},
                    {"name": "Cc", "value": "cc@x.com"},
                ]
            },
        }
        with _mock_gmail() as mock:
            mock.side_effect = [orig, {"id": "sent3", "threadId": "t1"}]
            result = json.loads(
                srv.gmail_send(in_reply_to="msg1", reply_all=True, body="noted")
            )

        assert result["sent"] is True

    @patch.object(srv, "build_raw", return_value="base64raw")
    def test_forward(self, mock_raw):
        orig = {
            "threadId": "t1",
            "payload": {
                "headers": [{"name": "Subject", "value": "Report"}]
            },
        }
        with _mock_gmail() as mock:
            mock.side_effect = [orig, {"id": "sent4", "threadId": "t1"}]
            result = json.loads(
                srv.gmail_send(forward_from="msg3", to="fwd@x.com", body="FYI")
            )

        assert result["sent"] is True


# ── Read state / Flag ────────────────────────────────────────


class TestGmailMarkRead:
    def test_mark_as_read(self):
        with _mock_gmail({"id": "msg1", "labelIds": []}) as mock:
            result = json.loads(srv.gmail_mark_read(message_id="msg1", read=True))

        mock.assert_called_once_with(
            "POST", "/messages/msg1/modify",
            body={"removeLabelIds": ["UNREAD"]},
        )

    def test_mark_as_unread(self):
        with _mock_gmail({"id": "msg1"}) as mock:
            srv.gmail_mark_read(message_id="msg1", read=False)

        mock.assert_called_once_with(
            "POST", "/messages/msg1/modify",
            body={"addLabelIds": ["UNREAD"]},
        )


class TestGmailFlag:
    def test_star_message(self):
        with _mock_gmail({"id": "msg1"}) as mock:
            srv.gmail_flag(message_id="msg1", flagged=True)

        mock.assert_called_once_with(
            "POST", "/messages/msg1/modify",
            body={"addLabelIds": ["STARRED"]},
        )

    def test_unstar_message(self):
        with _mock_gmail({"id": "msg1"}) as mock:
            srv.gmail_flag(message_id="msg1", flagged=False)

        mock.assert_called_once_with(
            "POST", "/messages/msg1/modify",
            body={"removeLabelIds": ["STARRED"]},
        )


# ── Move / Archive / Mark Spam / Delete ──────────────────────


class TestGmailMove:
    def test_move_to_label(self):
        with _mock_gmail({"id": "msg1"}) as mock:
            srv.gmail_move(message_id="msg1", destination="Label_123")

        mock.assert_called_once_with(
            "POST", "/messages/msg1/modify",
            body={"addLabelIds": ["Label_123"], "removeLabelIds": ["INBOX"]},
        )


class TestGmailArchive:
    def test_archive_message(self):
        with _mock_gmail({"id": "msg1"}) as mock:
            srv.gmail_archive(message_id="msg1")

        mock.assert_called_once_with(
            "POST", "/messages/msg1/modify",
            body={"removeLabelIds": ["INBOX"]},
        )


class TestGmailMarkSpam:
    def test_mark_spam(self):
        with _mock_gmail({"id": "msg1"}) as mock:
            srv.gmail_mark_spam(message_id="msg1")

        mock.assert_called_once_with(
            "POST", "/messages/msg1/modify",
            body={"addLabelIds": ["SPAM"], "removeLabelIds": ["INBOX"]},
        )


class TestGmailDelete:
    def test_delete_message(self):
        with _mock_gmail({}) as mock:
            result = json.loads(srv.gmail_delete(message_id="msg1"))

        mock.assert_called_once_with("POST", "/messages/msg1/trash")
        assert result["deleted"] is True
        assert result["message_id"] == "msg1"


# ── Mailbox management ───────────────────────────────────────


class TestGmailCreateMailbox:
    def test_create_label(self):
        with _mock_gmail({"id": "Label_new", "name": "MyLabel"}) as mock:
            result = json.loads(srv.gmail_create_mailbox(name="MyLabel"))

        mock.assert_called_once_with(
            "POST", "/labels",
            body={
                "name": "MyLabel",
                "labelListVisibility": "labelShow",
                "messageListVisibility": "show",
            },
        )
        assert result["name"] == "MyLabel"
