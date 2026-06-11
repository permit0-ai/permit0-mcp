"""Unit tests for permit0_gmail_mcp.auth — Google OAuth token management."""
from unittest.mock import patch, MagicMock, PropertyMock
import pathlib

import pytest

from permit0_gmail_mcp import auth


class TestGetToken:
    @patch.object(auth, "TOKEN_PATH")
    def test_returns_cached_valid_token(self, mock_path):
        mock_path.exists.return_value = True

        fake_creds = MagicMock()
        fake_creds.valid = True
        fake_creds.token = "cached_tok"

        with patch(
            "permit0_gmail_mcp.auth.Credentials.from_authorized_user_file",
            return_value=fake_creds,
        ):
            result = auth.get_token()

        assert result == "cached_tok"

    @patch.object(auth, "_save")
    @patch.object(auth, "TOKEN_PATH")
    def test_refreshes_expired_token(self, mock_path, mock_save):
        mock_path.exists.return_value = True

        fake_creds = MagicMock()
        fake_creds.valid = False
        fake_creds.expired = True
        fake_creds.refresh_token = "refresh_tok"
        fake_creds.token = "refreshed_tok"

        with patch(
            "permit0_gmail_mcp.auth.Credentials.from_authorized_user_file",
            return_value=fake_creds,
        ):
            result = auth.get_token()

        fake_creds.refresh.assert_called_once()
        mock_save.assert_called_once_with(fake_creds)
        assert result == "refreshed_tok"

    @patch.object(auth, "CREDENTIALS_PATH")
    @patch.object(auth, "TOKEN_PATH")
    def test_raises_if_no_credentials_file(self, mock_token_path, mock_creds_path):
        mock_token_path.exists.return_value = False
        mock_creds_path.exists.return_value = False
        mock_creds_path.__str__ = lambda self: "/fake/gmail_credentials.json"

        with pytest.raises(RuntimeError, match="Gmail OAuth credentials not found"):
            auth.get_token()

    @patch.object(auth, "_save")
    @patch.object(auth, "CREDENTIALS_PATH")
    @patch.object(auth, "TOKEN_PATH")
    def test_runs_interactive_flow_on_first_use(
        self, mock_token_path, mock_creds_path, mock_save
    ):
        mock_token_path.exists.return_value = False
        mock_creds_path.exists.return_value = True
        mock_creds_path.__str__ = lambda self: "/fake/gmail_credentials.json"

        fake_creds = MagicMock()
        fake_creds.token = "new_tok"
        fake_flow = MagicMock()
        fake_flow.run_local_server.return_value = fake_creds

        with patch(
            "permit0_gmail_mcp.auth.InstalledAppFlow.from_client_secrets_file",
            return_value=fake_flow,
        ):
            result = auth.get_token()

        fake_flow.run_local_server.assert_called_once_with(port=0, open_browser=False)
        mock_save.assert_called_once_with(fake_creds)
        assert result == "new_tok"


class TestSave:
    def test_writes_token_json(self, tmp_path):
        token_file = tmp_path / ".permit0" / "gmail_token.json"
        fake_creds = MagicMock()
        fake_creds.to_json.return_value = '{"token": "abc"}'

        with patch.object(auth, "TOKEN_PATH", token_file):
            auth._save(fake_creds)

        assert token_file.exists()
        assert token_file.read_text() == '{"token": "abc"}'
