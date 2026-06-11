"""Unit tests for permit0_gmail_mcp.gmail — Gmail API HTTP wrapper."""
from unittest.mock import patch, MagicMock

import httpx
import pytest

from permit0_gmail_mcp import gmail


class TestCall:
    @patch.object(gmail, "get_token", return_value="tok_abc")
    def test_get_request(self, mock_token):
        fake_resp = MagicMock(spec=httpx.Response)
        fake_resp.status_code = 200
        fake_resp.text = '{"messages": []}'
        fake_resp.json.return_value = {"messages": []}

        with patch("httpx.request", return_value=fake_resp) as mock_req:
            result = gmail.call("GET", "/messages", params={"maxResults": 5})

        mock_req.assert_called_once_with(
            "GET",
            "https://gmail.googleapis.com/gmail/v1/users/me/messages",
            headers={
                "Authorization": "Bearer tok_abc",
                "Content-Type": "application/json",
            },
            json=None,
            params={"maxResults": 5},
            timeout=30,
        )
        assert result == {"messages": []}

    @patch.object(gmail, "get_token", return_value="tok_abc")
    def test_post_request_with_body(self, mock_token):
        fake_resp = MagicMock(spec=httpx.Response)
        fake_resp.status_code = 200
        fake_resp.text = '{"id": "123"}'
        fake_resp.json.return_value = {"id": "123"}

        body = {"raw": "base64data"}
        with patch("httpx.request", return_value=fake_resp) as mock_req:
            result = gmail.call("POST", "/messages/send", body=body)

        mock_req.assert_called_once_with(
            "POST",
            "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
            headers={
                "Authorization": "Bearer tok_abc",
                "Content-Type": "application/json",
            },
            json=body,
            params=None,
            timeout=30,
        )
        assert result == {"id": "123"}

    @patch.object(gmail, "get_token", return_value="tok_abc")
    def test_error_raises_runtime_error(self, mock_token):
        fake_resp = MagicMock(spec=httpx.Response)
        fake_resp.status_code = 403
        fake_resp.text = "Forbidden"

        with patch("httpx.request", return_value=fake_resp):
            with pytest.raises(RuntimeError, match="gmail error 403: Forbidden"):
                gmail.call("GET", "/messages")

    @patch.object(gmail, "get_token", return_value="tok_abc")
    def test_empty_response_returns_empty_dict(self, mock_token):
        fake_resp = MagicMock(spec=httpx.Response)
        fake_resp.status_code = 200
        fake_resp.text = ""

        with patch("httpx.request", return_value=fake_resp):
            result = gmail.call("DELETE", "/messages/123/trash")

        assert result == {}
