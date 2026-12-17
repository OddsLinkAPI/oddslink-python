"""Shared request building, retry rules, quota headers and response parsing."""

from __future__ import annotations

import os
import random
from dataclasses import dataclass
from typing import Any, Callable, List, Mapping, Optional, Type, TypeVar

import httpx
from pydantic import BaseModel, TypeAdapter

from ._version import __version__
from .errors import AuthenticationError, OddsLinkConnectionError, OddsLinkError, error_code

DEFAULT_BASE_URL = "https://oddslink.app"
DEFAULT_TIMEOUT = 30.0
DEFAULT_MAX_RETRIES = 3
API_KEY_ENV = "ODDSLINK_API_KEY"

BACKOFF_BASE = 0.5
BACKOFF_CAP = 30.0
MAX_WAIT = 60.0

M = TypeVar("M", bound=BaseModel)
R = TypeVar("R")


@dataclass(frozen=True)
class RateLimit:
    """Quota and speed-limit headers from the last response. A value the response
    did not carry is None (the ``x-requests-*`` trio is absent on a rejected key and
    on 429 SPEED_LIMIT)."""

    limit: Optional[int] = None
    remaining: Optional[int] = None
    reset: Optional[int] = None
    request_id: Optional[str] = None
    requests_used: Optional[int] = None
    requests_remaining: Optional[int] = None
    requests_last: Optional[int] = None

    @classmethod
    def from_headers(cls, headers: Mapping[str, str]) -> RateLimit:
        def num(name: str) -> Optional[int]:
            value = headers.get(name)
            if value is None:
                return None
            try:
                return int(float(value))
            except ValueError:
                return None

        return cls(
            limit=num("x-ratelimit-limit"),
            remaining=num("x-ratelimit-remaining"),
            reset=num("x-ratelimit-reset"),
            request_id=headers.get("x-request-id"),
            requests_used=num("x-requests-used"),
            requests_remaining=num("x-requests-remaining"),
            requests_last=num("x-requests-last"),
        )


def resolve_api_key(api_key: Optional[str]) -> str:
    key = api_key if api_key is not None else os.environ.get(API_KEY_ENV)
    key = key.strip() if key else key
    if not key:
        raise AuthenticationError(
            f"No API key. Pass api_key= or set the {API_KEY_ENV} environment variable.",
            code="MISSING_KEY",
        )
    return key


def default_headers(api_key: str) -> dict[str, str]:
    return {
        "X-API-Key": api_key,
        "Accept": "application/json",
        "Accept-Encoding": "gzip",
        "User-Agent": f"oddslink-python/{__version__}",
    }


def should_retry(response: httpx.Response) -> bool:
    """429 SPEED_LIMIT, 503 ODDS_UNAVAILABLE, 500, 502, 504.
    Never 429 ALLOWANCE_SPENT, another 503 code, or other 4xx."""
    status = response.status_code
    if status == 429:
        return error_code(response) == "SPEED_LIMIT"
    if status == 503:
        return error_code(response) == "ODDS_UNAVAILABLE"
    return status in (500, 502, 504)


def read_body(response: httpx.Response, parse: Callable[[Any], R]) -> R:
    """Parse a 2xx answer. Bad JSON or an unexpected shape becomes an OddsLinkError."""
    try:
        return parse(response.json())
    except ValueError as exc:  # JSONDecodeError and pydantic's ValidationError
        raise OddsLinkError(
            f"Could not read the answer from {response.request.url.path}: {exc}",
            status_code=response.status_code,
            request_id=response.headers.get("x-request-id"),
            headers=response.headers,
        ) from exc


def connection_error(exc: Exception, api_key: str) -> OddsLinkConnectionError:
    """Wrap a transport error. A bad key value can be echoed in httpx's own message:
    it is replaced by ``***``, and the caller drops the original exception then."""
    message = f"Request failed: {type(exc).__name__}: {exc}"
    return OddsLinkConnectionError(message.replace(api_key, "***"))


def retry_delay(attempt: int, response: Optional[httpx.Response]) -> float:
    """Retry-After when the response has one, else exponential backoff with jitter.
    ``attempt`` counts from 0."""
    if response is not None:
        value = response.headers.get("retry-after")
        if value is not None:
            try:
                return min(max(0.0, float(value)), MAX_WAIT)
            except ValueError:
                pass
    delay: float = min(BACKOFF_BASE * (2**attempt), BACKOFF_CAP)
    jitter: float = random.uniform(0, delay / 4)
    return min(delay + jitter, MAX_WAIT)


def parse_list(model: Type[M]) -> Callable[[Any], List[M]]:
    adapter = TypeAdapter(List[model])  # type: ignore[valid-type]
    return adapter.validate_python
