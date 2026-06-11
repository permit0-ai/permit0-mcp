"""Unit tests for permit0_outlook_mcp.auth — MSAL device-code auth."""
from unittest.mock import patch, MagicMock

import pytest

from permit0_outlook_mcp import auth


class TestGetToken:
    @patch.object(auth, "TOKEN_CACHE")
    def test_returns_cached_silent_token(self, mock_cache_path):
        mock_cache_path.exists.return_value = True
        mock_cache_path.read_text.return_value = '{"AccessToken": {}}'

        fake_app = MagicMock()
        fake_app.get_accounts.return_value = [{"username": "user@test.com"}]
        fake_app.acquire_token_silent.return_value = {"access_token": "silent_tok"}

        with patch("msal.SerializableTokenCache") as MockCache, \
             patch("msal.PublicClientApplication", return_value=fake_app):
            MockCache.return_value.has_state_changed = False
            result = auth.get_token()

        assert result == "silent_tok"
        fake_app.acquire_token_silent.assert_called_once()

    @patch.object(auth, "_save_cache")
    @patch.object(auth, "TOKEN_CACHE")
    def test_device_code_flow_when_no_accounts(self, mock_cache_path, mock_save):
        mock_cache_path.exists.return_value = False

        fake_app = MagicMock()
        fake_app.get_accounts.return_value = []
        fake_app.initiate_device_flow.return_value = {
            "user_code": "ABC123",
            "message": "Go to https://... and enter ABC123",
        }
        fake_app.acquire_token_by_device_flow.return_value = {
            "access_token": "device_tok"
        }

        with patch("msal.SerializableTokenCache") as MockCache, \
             patch("msal.PublicClientApplication", return_value=fake_app):
            MockCache.return_value.has_state_changed = True
            result = auth.get_token()

        assert result == "device_tok"
        fake_app.initiate_device_flow.assert_called_once_with(scopes=auth.SCOPES)

    @patch.object(auth, "TOKEN_CACHE")
    def test_device_code_flow_raises_on_failure(self, mock_cache_path):
        mock_cache_path.exists.return_value = False

        fake_app = MagicMock()
        fake_app.get_accounts.return_value = []
        fake_app.initiate_device_flow.return_value = {"error": "something broke"}

        with patch("msal.SerializableTokenCache"), \
             patch("msal.PublicClientApplication", return_value=fake_app):
            with pytest.raises(RuntimeError, match="device flow failed"):
                auth.get_token()

    @patch.object(auth, "_save_cache")
    @patch.object(auth, "TOKEN_CACHE")
    def test_raises_when_acquire_fails(self, mock_cache_path, mock_save):
        mock_cache_path.exists.return_value = False

        fake_app = MagicMock()
        fake_app.get_accounts.return_value = []
        fake_app.initiate_device_flow.return_value = {
            "user_code": "XYZ",
            "message": "Enter code",
        }
        fake_app.acquire_token_by_device_flow.return_value = {
            "error_description": "user cancelled"
        }

        with patch("msal.SerializableTokenCache") as MockCache, \
             patch("msal.PublicClientApplication", return_value=fake_app):
            MockCache.return_value.has_state_changed = True
            with pytest.raises(RuntimeError, match="auth failed: user cancelled"):
                auth.get_token()

    @patch.object(auth, "TOKEN_CACHE")
    def test_silent_refresh_falls_back_to_device_code(self, mock_cache_path):
        mock_cache_path.exists.return_value = True
        mock_cache_path.read_text.return_value = "{}"

        fake_app = MagicMock()
        fake_app.get_accounts.return_value = [{"username": "user@test.com"}]
        fake_app.acquire_token_silent.return_value = None
        fake_app.initiate_device_flow.return_value = {
            "user_code": "CODE",
            "message": "msg",
        }
        fake_app.acquire_token_by_device_flow.return_value = {
            "access_token": "fallback_tok"
        }

        with patch("msal.SerializableTokenCache") as MockCache, \
             patch("msal.PublicClientApplication", return_value=fake_app):
            MockCache.return_value.has_state_changed = True
            result = auth.get_token()

        assert result == "fallback_tok"


class TestSaveCache:
    def test_writes_cache_when_changed(self, tmp_path):
        token_file = tmp_path / ".permit0" / "outlook_token.json"
        mock_cache = MagicMock()
        mock_cache.has_state_changed = True
        mock_cache.serialize.return_value = '{"cached": true}'

        with patch.object(auth, "TOKEN_CACHE", token_file):
            auth._save_cache(mock_cache)

        assert token_file.exists()
        assert token_file.read_text() == '{"cached": true}'

    def test_skips_write_when_unchanged(self, tmp_path):
        token_file = tmp_path / ".permit0" / "outlook_token.json"
        mock_cache = MagicMock()
        mock_cache.has_state_changed = False

        with patch.object(auth, "TOKEN_CACHE", token_file):
            auth._save_cache(mock_cache)

        assert not token_file.exists()
