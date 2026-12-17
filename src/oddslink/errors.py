"""Exceptions raised by the OddsLink client.

Every error is an :class:`OddsLinkError`. API errors carry the parsed envelope
(``{"error": {"code", "message", "docs_url", "request_id", ...}}``); extra keys in
the envelope (``valid_bookmakers``, ``stored_commence_times``, ``current_plan``,
``required_plan``, ...) are in ``details``.
"""

from __future__ import annotations

from typing import Any, Mapping, Optional

import httpx

__all__ = [
    "AllowanceSpentError",
    "AmbiguousEventError",
    "AuthenticationError",
    "BadRequestError",
    "InvalidBookmakerError",
    "NotFoundError",
    "OddsLinkConnectionError",
    "OddsLinkError",
    "OddsUnavailableError",
    "PlanRequiredError",
    "RateLimitError",
    "ServerError",
    "ValidationError",
]


class OddsLinkError(Exception):
    """Base class for every error this package raises."""

    def __init__(
        self,
        message: str,
        *,
        status_code: Optional[int] = None,
        code: Optional[str] = None,
        request_id: Optional[str] = None,
        docs_url: Optional[str] = None,
        details: Optional[Mapping[str, Any]] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.request_id = request_id
        self.docs_url = docs_url
        self.details: dict[str, Any] = dict(details or {})
        self.headers: dict[str, str] = dict(headers or {})

    def __str__(self) -> str:
        parts = []
        if self.status_code is not None:
            parts.append(str(self.status_code))
        if self.code:
            parts.append(self.code)
        prefix = " ".join(parts)
        text = f"{prefix}: {self.message}" if prefix else self.message
        if self.request_id:
            text += f" (request_id={self.request_id})"
        return text


class BadRequestError(OddsLinkError):
    """400 BAD_REQUEST, INVALID_PARAMETER."""


class AuthenticationError(OddsLinkError):
    """401 MISSING_KEY, INVALID_KEY."""


class PlanRequiredError(OddsLinkError):
    """403 PLAN_REQUIRED: the call needs a higher plan."""

    @property
    def current_plan(self) -> Optional[str]:
        value = self.details.get("current_plan")
        return value if isinstance(value, str) else None

    @property
    def required_plan(self) -> Optional[str]:
        value = self.details.get("required_plan")
        return value if isinstance(value, str) else None


class NotFoundError(OddsLinkError):
    """404 UNKNOWN_SPORT, UNKNOWN_EVENT, NOT_FOUND."""


class AmbiguousEventError(OddsLinkError):
    """409 AMBIGUOUS_EVENT: retry with ``stored_commence_time`` set to one of
    ``stored_commence_times``."""

    @property
    def stored_commence_times(self) -> list[Any]:
        value = self.details.get("stored_commence_times")
        return list(value) if isinstance(value, list) else []


class ValidationError(OddsLinkError):
    """422 VALIDATION_ERROR, INVALID_MARKET, INVALID_CURSOR, INVALID_STORED_COMMENCE_TIME, ..."""

    @property
    def stored_commence_times(self) -> list[Any]:
        value = self.details.get("stored_commence_times")
        return list(value) if isinstance(value, list) else []


class InvalidBookmakerError(ValidationError):
    """422 INVALID_BOOKMAKER: ``valid_bookmakers`` lists the accepted keys."""

    @property
    def valid_bookmakers(self) -> list[str]:
        value = self.details.get("valid_bookmakers")
        return [str(v) for v in value] if isinstance(value, list) else []


class RateLimitError(OddsLinkError):
    """429 SPEED_LIMIT: too many requests per second. Retried automatically."""

    @property
    def retry_after(self) -> Optional[float]:
        return _retry_after(self.headers)


class AllowanceSpentError(OddsLinkError):
    """429 ALLOWANCE_SPENT: the monthly allowance is used up. Never retried."""


class ServerError(OddsLinkError):
    """5xx errors. 500, 502 and 504 are retried automatically."""


class OddsUnavailableError(ServerError):
    """503 (ODDS_UNAVAILABLE and any other): retried automatically, honouring Retry-After."""

    @property
    def retry_after(self) -> Optional[float]:
        return _retry_after(self.headers)


class OddsLinkConnectionError(OddsLinkError):
    """The request never got an HTTP response (network error or timeout)."""


_BY_CODE: dict[str, type[OddsLinkError]] = {
    "PLAN_REQUIRED": PlanRequiredError,
    "AMBIGUOUS_EVENT": AmbiguousEventError,
    "INVALID_BOOKMAKER": InvalidBookmakerError,
    "SPEED_LIMIT": RateLimitError,
    "ALLOWANCE_SPENT": AllowanceSpentError,
    "ODDS_UNAVAILABLE": OddsUnavailableError,
}

_BY_STATUS: dict[int, type[OddsLinkError]] = {
    400: BadRequestError,
    401: AuthenticationError,
    403: PlanRequiredError,
    404: NotFoundError,
    409: AmbiguousEventError,
    422: ValidationError,
    429: RateLimitError,
}

_ENVELOPE_KEYS = {"code", "message", "docs_url", "request_id"}


def _retry_after(headers: Mapping[str, str]) -> Optional[float]:
    for key, value in headers.items():
        if key.lower() == "retry-after":
            try:
                return max(0.0, float(value))
            except ValueError:
                return None
    return None


def error_code(response: httpx.Response) -> Optional[str]:
    """The ``error.code`` of an error response, or None if the body is not an envelope."""
    try:
        body = response.json()
    except ValueError:
        return None
    if isinstance(body, dict) and isinstance(body.get("error"), dict):
        code = body["error"].get("code")
        return code if isinstance(code, str) else None
    return None


def error_from_response(response: httpx.Response) -> OddsLinkError:
    """Build the matching exception for a non-2xx response."""
    status = response.status_code
    err: dict[str, Any] = {}
    try:
        body = response.json()
        if isinstance(body, dict) and isinstance(body.get("error"), dict):
            err = body["error"]
    except ValueError:
        pass
    code = err.get("code") if isinstance(err.get("code"), str) else None
    message = err.get("message") if isinstance(err.get("message"), str) else None
    if message is None:
        message = response.reason_phrase or f"HTTP {status}"
    cls = _BY_CODE.get(code or "") or _BY_STATUS.get(status)
    if cls is None:
        cls = ServerError if status >= 500 else OddsLinkError
    request_id = err.get("request_id") or response.headers.get("x-request-id")
    return cls(
        message,
        status_code=status,
        code=code,
        request_id=request_id if isinstance(request_id, str) else None,
        docs_url=err.get("docs_url") if isinstance(err.get("docs_url"), str) else None,
        details={k: v for k, v in err.items() if k not in _ENVELOPE_KEYS},
        headers=dict(response.headers),
    )
