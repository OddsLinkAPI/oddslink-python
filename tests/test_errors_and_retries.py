"""Error mapping, retry rules and quota headers. Retry tests count mock calls."""

from __future__ import annotations

import logging
from typing import Any

import httpx
import pytest
from conftest import KEY, Mock, error, fixture, reply

import oddslink
from oddslink import (
    AllowanceSpentError,
    AmbiguousEventError,
    AuthenticationError,
    BadRequestError,
    InvalidBookmakerError,
    NotFoundError,
    OddsLinkConnectionError,
    OddsLinkError,
    OddsUnavailableError,
    PlanRequiredError,
    RateLimitError,
    ServerError,
    ValidationError,
)

SPORTS = lambda c: c.sports.list()  # noqa: E731

STATUS = {
    "BAD_REQUEST": (400, BadRequestError),
    "INVALID_PARAMETER": (400, BadRequestError),
    "MISSING_KEY": (401, AuthenticationError),
    "INVALID_KEY": (401, AuthenticationError),
    "PLAN_REQUIRED": (403, PlanRequiredError),
    "UNKNOWN_SPORT": (404, NotFoundError),
    "UNKNOWN_EVENT": (404, NotFoundError),
    "NOT_FOUND": (404, NotFoundError),
    "AMBIGUOUS_EVENT": (409, AmbiguousEventError),
    "VALIDATION_ERROR": (422, ValidationError),
    "INVALID_BOOKMAKER": (422, InvalidBookmakerError),
    "INVALID_MARKET": (422, ValidationError),
    "INVALID_CURSOR": (422, ValidationError),
    "INVALID_STORED_COMMENCE_TIME": (422, ValidationError),
    "SPEED_LIMIT": (429, RateLimitError),
    "ALLOWANCE_SPENT": (429, AllowanceSpentError),
    "ODDS_UNAVAILABLE": (503, OddsUnavailableError),
    "INTERNAL_ERROR": (500, ServerError),
}


@pytest.mark.parametrize("code", sorted(STATUS))
def test_error_mapping(api: Any, code: str) -> None:
    status, cls = STATUS[code]
    examples = fixture("errors")
    body = examples.get(code) or error(status, code).json()
    mock = Mock(httpx.Response(status, json=body, headers={"X-Request-Id": "req_hdr"}))
    with pytest.raises(cls) as info:
        api.run(mock, SPORTS, max_retries=0)
    err = info.value
    assert isinstance(err, OddsLinkError)
    assert err.status_code == status
    assert err.code == code
    assert err.message == body["error"]["message"]
    assert err.request_id == body["error"]["request_id"]
    assert err.docs_url == body["error"]["docs_url"]
    assert err.headers["x-request-id"] == "req_hdr"
    assert code in str(err)


def test_error_details(api: Any) -> None:
    examples = fixture("errors")
    with pytest.raises(PlanRequiredError) as plan:
        api.run(Mock(httpx.Response(403, json=examples["PLAN_REQUIRED"])), SPORTS)
    assert (plan.value.current_plan, plan.value.required_plan) == ("starter", "growth")

    with pytest.raises(AmbiguousEventError) as amb:
        api.run(Mock(httpx.Response(409, json=examples["AMBIGUOUS_EVENT"])), SPORTS)
    assert amb.value.stored_commence_times == [1790528400, 1790539200]

    with pytest.raises(InvalidBookmakerError) as book:
        api.run(Mock(httpx.Response(422, json=examples["INVALID_BOOKMAKER"])), SPORTS)
    assert "draftkings" in book.value.valid_bookmakers
    assert book.value.details["valid_bookmakers"] == book.value.valid_bookmakers


@pytest.mark.parametrize(
    "status,cls",
    [
        (400, BadRequestError),
        (401, AuthenticationError),
        (403, PlanRequiredError),
        (404, NotFoundError),
        (409, AmbiguousEventError),
        (422, ValidationError),
        (418, OddsLinkError),
        (503, ServerError),
        (507, ServerError),
    ],
)
def test_unknown_code_falls_back_to_status_class(api: Any, status: int, cls: Any) -> None:
    with pytest.raises(cls) as info:
        api.run(Mock(error(status, "SOMETHING_NEW")), SPORTS, max_retries=0)
    assert info.value.code == "SOMETHING_NEW"
    assert type(info.value) is cls


def test_non_json_error_body(api: Any) -> None:
    with pytest.raises(ServerError) as info:
        api.run(Mock(httpx.Response(502, text="<html>bad gateway</html>")), SPORTS, max_retries=0)
    assert info.value.status_code == 502 and info.value.code is None


# -- Retries: one extra HTTP request per attempt, counted ------------------------------


def test_speed_limit_retries_once_and_honours_retry_after(api: Any) -> None:
    mock = Mock(error(429, "SPEED_LIMIT", {"Retry-After": "2"}), reply(200, fixture("sports")))
    result = api.run(mock, SPORTS)
    assert mock.count == 2
    assert api.sleeps == [2.0]
    assert len(result) == len(fixture("sports"))


@pytest.mark.parametrize("status", [500, 502, 503, 504])
def test_retryable_5xx_then_success(api: Any, status: int) -> None:
    code = "ODDS_UNAVAILABLE" if status == 503 else "INTERNAL_ERROR"
    headers = {"Retry-After": "1"} if status == 503 else {}
    mock = Mock(error(status, code, headers), reply(200, []))
    api.run(mock, SPORTS)
    assert mock.count == 2
    assert len(api.sleeps) == 1
    if status == 503:
        assert api.sleeps == [1.0]
    else:
        assert 0.5 <= api.sleeps[0] <= 0.625


def test_network_error_then_success(api: Any) -> None:
    mock = Mock(httpx.ConnectError("boom"), reply(200, []))
    assert api.run(mock, SPORTS) == []
    assert mock.count == 2


def test_timeout_retries_until_exhausted(api: Any) -> None:
    mock = Mock(httpx.ReadTimeout("slow"))
    with pytest.raises(OddsLinkConnectionError):
        api.run(mock, SPORTS, max_retries=2)
    assert mock.count == 3
    assert len(api.sleeps) == 2


def test_retries_exhausted_raise_last_error(api: Any) -> None:
    mock = Mock(error(500, "INTERNAL_ERROR"))
    with pytest.raises(ServerError):
        api.run(mock, SPORTS)
    assert mock.count == 4  # 1 + max_retries (3)
    assert len(api.sleeps) == 3
    # Exponential backoff: 0.5, 1, 2 (plus up to 25% jitter).
    for wait, base in zip(api.sleeps, [0.5, 1.0, 2.0]):
        assert base <= wait <= base * 1.25


def test_max_retries_zero_sends_one_request(api: Any) -> None:
    mock = Mock(error(429, "SPEED_LIMIT", {"Retry-After": "1"}))
    with pytest.raises(RateLimitError) as info:
        api.run(mock, SPORTS, max_retries=0)
    assert mock.count == 1
    assert info.value.retry_after == 1.0


def test_retry_after_is_capped(api: Any) -> None:
    mock = Mock(error(429, "SPEED_LIMIT", {"Retry-After": "900"}), reply(200, []))
    api.run(mock, SPORTS)
    assert api.sleeps == [60.0]


@pytest.mark.parametrize(
    "status,code",
    [
        (429, "ALLOWANCE_SPENT"),
        (400, "BAD_REQUEST"),
        (401, "INVALID_KEY"),
        (403, "PLAN_REQUIRED"),
        (404, "UNKNOWN_EVENT"),
        (409, "AMBIGUOUS_EVENT"),
        (422, "INVALID_MARKET"),
    ],
)
def test_no_retry(api: Any, status: int, code: str) -> None:
    mock = Mock(error(status, code), reply(200, []))
    with pytest.raises(OddsLinkError):
        api.run(mock, SPORTS)
    assert mock.count == 1
    assert api.sleeps == []


def test_negative_max_retries_rejected() -> None:
    with pytest.raises(ValueError):
        oddslink.OddsLink(api_key=KEY, max_retries=-1)


# -- Quota headers --------------------------------------------------------------------


def test_quota_headers_parsed(api: Any) -> None:
    headers = {
        "X-RateLimit-Limit": "10",
        "X-RateLimit-Remaining": "9",
        "X-RateLimit-Reset": "1",
        "X-Request-Id": "req_abc",
        "x-requests-used": "120",
        "x-requests-remaining": "880",
        "x-requests-last": "1",
    }
    api.run(Mock(reply(200, [], headers)), SPORTS)
    assert api.client.last_rate_limit == oddslink.RateLimit(
        limit=10,
        remaining=9,
        reset=1,
        request_id="req_abc",
        requests_used=120,
        requests_remaining=880,
        requests_last=1,
    )


def test_quota_headers_missing_on_speed_limit(api: Any) -> None:
    headers = {"X-RateLimit-Limit": "10", "X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "1"}
    with pytest.raises(RateLimitError):
        api.run(Mock(error(429, "SPEED_LIMIT", headers)), SPORTS, max_retries=0)
    rl = api.client.last_rate_limit
    assert (rl.limit, rl.remaining, rl.reset) == (10, 0, 1)
    assert (rl.requests_used, rl.requests_remaining, rl.requests_last) == (None, None, None)


# -- The key never leaks ---------------------------------------------------------------


def test_api_key_not_in_errors_or_logs(api: Any, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    api.run(Mock(reply(200, [])), SPORTS)
    with pytest.raises(OddsLinkError) as info:
        api.run(Mock(error(401, "INVALID_KEY")), SPORTS)
    with pytest.raises(OddsLinkConnectionError) as conn:
        api.run(Mock(httpx.ConnectError("refused")), SPORTS, max_retries=0)
    for err in (info.value, conn.value):
        assert KEY not in str(err)
        assert KEY not in repr(err)
        assert KEY not in repr(vars(err))
    assert KEY not in caplog.text
    assert KEY not in repr(api.client)


def test_missing_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ODDSLINK_API_KEY", raising=False)
    with pytest.raises(AuthenticationError) as info:
        oddslink.OddsLink()
    assert info.value.code == "MISSING_KEY"
    with pytest.raises(AuthenticationError):
        oddslink.AsyncOddsLink()


def test_key_from_env(api: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ODDSLINK_API_KEY", "env-key-placeholder")
    mock = Mock(reply(200, []))
    api.run(mock, SPORTS, api_key=None)
    assert mock.last.headers["X-API-Key"] == "env-key-placeholder"


@pytest.mark.filterwarnings("ignore:A test tried to use socket")
def test_network_is_blocked_in_tests() -> None:
    import socket

    from pytest_socket import SocketBlockedError

    with pytest.raises(SocketBlockedError):
        socket.socket(socket.AF_INET, socket.SOCK_STREAM)
