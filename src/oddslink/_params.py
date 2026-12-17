"""Query and path building shared by the sync and async clients."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Mapping, Optional, Sequence, Union
from urllib.parse import quote

ListParam = Union[str, Sequence[str]]
"""A list of keys, or one comma-separated string."""

TimeParam = Union[str, int, datetime]
"""An ISO 8601 string, a datetime (naive ones are taken as UTC), or Unix seconds (history only)."""

Devig = Union[bool, str]
"""True, False, or a method: "power", "multiplicative", "shin", "additive"."""

Fees = Union[bool, str]
"""True, False, or "taker"."""


def _value(value: Any) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, datetime):
        when = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
        return when.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    if isinstance(value, str):
        return value
    if isinstance(value, (list, tuple, set, frozenset)):
        return ",".join(str(v) for v in value)
    return str(value)


def query(params: Mapping[str, Any]) -> dict[str, str]:
    """Drop None values; join lists with commas; booleans become "true"/"false"."""
    out: dict[str, str] = {}
    for key, value in params.items():
        text = _value(value)
        if text is not None:
            out[key] = text
    return out


def seg(value: str) -> str:
    """URL-encode one path segment (sport keys, event ids)."""
    text = str(value)
    # "." and ".." would be collapsed by URL parsing and hit another path.
    if text in ("", ".", ".."):
        raise ValueError(f"Invalid path segment: {text!r}")
    return quote(text, safe="")


def require(name: str, value: Any) -> None:
    if value is None or value == "" or (not isinstance(value, str) and len(value) == 0):
        raise ValueError(f"{name} is required")
