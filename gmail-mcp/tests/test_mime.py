"""Unit tests for permit0_gmail_mcp.mime — RFC 2822 message builder."""
import base64
import email

import pytest

from permit0_gmail_mcp.mime import build_raw


def _decode(raw: str) -> email.message.Message:
    """Decode a urlsafe-base64-encoded RFC 2822 message."""
    return email.message_from_bytes(base64.urlsafe_b64decode(raw))


class TestBuildRaw:
    def test_minimal_message(self):
        raw = build_raw(to="alice@example.com", subject="Hi", body="Hello")
        msg = _decode(raw)
        assert msg["To"] == "alice@example.com"
        assert msg["Subject"] == "Hi"
        assert msg.get_payload(decode=True).decode("utf-8") == "Hello"

    def test_empty_fields_omitted(self):
        raw = build_raw(body="just body")
        msg = _decode(raw)
        assert msg["To"] is None
        assert msg["Subject"] is None
        assert msg["Cc"] is None
        assert msg["Bcc"] is None
        assert msg.get_payload(decode=True).decode("utf-8") == "just body"

    def test_cc_and_bcc(self):
        raw = build_raw(
            to="a@x.com", subject="S", body="B",
            cc="b@x.com", bcc="c@x.com",
        )
        msg = _decode(raw)
        assert msg["Cc"] == "b@x.com"
        assert msg["Bcc"] == "c@x.com"

    def test_in_reply_to_sets_headers(self):
        raw = build_raw(
            to="a@x.com", subject="Re: Hi", body="reply",
            in_reply_to="<msg123@x.com>",
        )
        msg = _decode(raw)
        assert msg["In-Reply-To"] == "<msg123@x.com>"
        # References defaults to in_reply_to when not provided separately
        assert msg["References"] == "<msg123@x.com>"

    def test_in_reply_to_with_explicit_references(self):
        raw = build_raw(
            to="a@x.com", subject="Re: Hi", body="reply",
            in_reply_to="<msg456@x.com>",
            references="<msg123@x.com> <msg456@x.com>",
        )
        msg = _decode(raw)
        assert msg["In-Reply-To"] == "<msg456@x.com>"
        assert msg["References"] == "<msg123@x.com> <msg456@x.com>"

    def test_no_in_reply_to_no_threading_headers(self):
        raw = build_raw(to="a@x.com", subject="New", body="new msg")
        msg = _decode(raw)
        assert msg["In-Reply-To"] is None
        assert msg["References"] is None

    def test_output_is_valid_base64url(self):
        raw = build_raw(to="test@test.com", subject="Test", body="content")
        # Should not contain + or / (base64url uses - and _ instead)
        assert "+" not in raw
        assert "/" not in raw
        # Should decode without error
        decoded = base64.urlsafe_b64decode(raw + "==")  # pad if needed
        assert b"test@test.com" in decoded

    def test_unicode_body(self):
        raw = build_raw(to="a@x.com", subject="Unicode", body="Héllo wörld 你好")
        msg = _decode(raw)
        assert "Héllo wörld 你好" in msg.get_payload(decode=True).decode("utf-8")

    def test_content_type_plain_utf8(self):
        raw = build_raw(to="a@x.com", subject="S", body="B")
        msg = _decode(raw)
        assert msg.get_content_type() == "text/plain"
        assert msg.get_content_charset() == "utf-8"
