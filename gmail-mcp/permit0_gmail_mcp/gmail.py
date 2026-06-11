"""Gmail API HTTP wrapper — delegates to the shared AuthenticatedClient."""

from permit0_mcp_shared.http import AuthenticatedClient

from .auth import get_token

_client = AuthenticatedClient(
    base_url="https://gmail.googleapis.com/gmail/v1/users/me",
    error_label="gmail",
    get_token=get_token,
)

call = _client.call
