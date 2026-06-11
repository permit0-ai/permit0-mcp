"""JSON response formatting for MCP tool results."""

import json


def to_json(obj: object) -> str:
    """Serialize *obj* to a pretty-printed JSON string."""
    return json.dumps(obj, indent=2, ensure_ascii=False)
