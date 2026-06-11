"""Unit tests for permit0_outlook_mcp.graph — Microsoft Graph HTTP wrapper."""
from unittest.mock import patch, MagicMock

import httpx
import pytest

from permit0_outlook_mcp import graph


class TestCall:
    @patch.object(graph, "get_token", return_value="tok_outlook")
    def test_get_request(self, mock_token):
        fake_resp = MagicMock(spec=httpx.Response)
        fake_resp.status_code = 200
        fake_resp.text = '{"value": []}'
        fake_resp.json.return_value = {"value": []}

        with patch("httpx.request", return_value=fake_resp) as mock_req:
            result = graph.call("GET", "/me/messages")

        mock_req.assert_called_once_with(
            "GET",
            "https://graph.microsoft.com/v1.0/me/messages",
            headers={
                "Authorization": "Bearer tok_outlook",
                "Content-Type": "application/json",
            },
            json=None,
            timeout=30,
        )
        assert result == {"value": []}

    @patch.object(graph, "get_token", return_value="tok_outlook")
    def test_post_request_with_body(self, mock_token):
        fake_resp = MagicMock(spec=httpx.Response)
        fake_resp.status_code = 201
        fake_resp.text = '{"id": "msg1"}'
        fake_resp.json.return_value = {"id": "msg1"}

        body = {"subject": "Test"}
        with patch("httpx.request", return_value=fake_resp) as mock_req:
            result = graph.call("POST", "/me/messages", body)

        mock_req.assert_called_once_with(
            "POST",
            "https://graph.microsoft.com/v1.0/me/messages",
            headers={
                "Authorization": "Bearer tok_outlook",
                "Content-Type": "application/json",
            },
            json=body,
            timeout=30,
        )
        assert result == {"id": "msg1"}

    @patch.object(graph, "get_token", return_value="tok_outlook")
    def test_error_raises_runtime_error(self, mock_token):
        fake_resp = MagicMock(spec=httpx.Response)
        fake_resp.status_code = 401
        fake_resp.text = "Unauthorized"

        with patch("httpx.request", return_value=fake_resp):
            with pytest.raises(RuntimeError, match="graph error 401: Unauthorized"):
                graph.call("GET", "/me/messages")

    @patch.object(graph, "get_token", return_value="tok_outlook")
    def test_empty_response_returns_empty_dict(self, mock_token):
        fake_resp = MagicMock(spec=httpx.Response)
        fake_resp.status_code = 204
        fake_resp.text = ""

        with patch("httpx.request", return_value=fake_resp):
            result = graph.call("DELETE", "/me/messages/123")

        assert result == {}
