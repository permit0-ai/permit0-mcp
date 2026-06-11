"""Microsoft Graph HTTP wrapper — delegates to the shared AuthenticatedClient."""

from permit0_mcp_shared.http import AuthenticatedClient

from .auth import get_token

_client = AuthenticatedClient(
    base_url="https://graph.microsoft.com/v1.0",
    error_label="graph",
    get_token=get_token,
)

call = _client.call
