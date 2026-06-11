"""Input-validation helpers shared across Outlook MCP tools."""
from __future__ import annotations

import re

# Graph IDs are typically alphanumeric / base64url.  Reject anything with
# path-separator or query-string characters that could redirect the
# downstream HTTP request to an unintended endpoint.
_SAFE_ID = re.compile(r"^[A-Za-z0-9_\-+=.]+$")


def safe_id(value: str, name: str = "id") -> str:
    """Return *value* unchanged if it looks like a valid API identifier.

    Raises ``ValueError`` for empty strings or strings containing
    path-separator (``/``), query-string (``?``, ``#``), or other
    characters that could alter the request target.
    """
    if not value:
        raise ValueError(f"{name} must not be empty")
    if not _SAFE_ID.match(value):
        raise ValueError(f"{name} contains invalid characters")
    return value


def escape_odata_string(value: str) -> str:
    """Escape a value for use inside an OData single-quoted string literal.

    OData escapes embedded single quotes by doubling them (``''``).
    """
    return value.replace("'", "''")


def escape_odata_search(value: str) -> str:
    """Escape a value for use inside an OData ``$search`` double-quoted phrase.

    Strips double-quote characters to prevent breaking out of the phrase.
    """
    return value.replace('"', "")
