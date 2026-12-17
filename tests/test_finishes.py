from __future__ import annotations

from typing import Any

import httpx
import pytest
from conftest import KEY, Mock, error, reply
from test_models_and_replay import names, series

import oddslink
from oddslink import OddsLink, OddsLinkConnectionError, OddsLinkError

SPORTS = lambda c: c.sports.list()  # noqa: E731


def test_any_503_is_retried(api: Any) -> None:
    mock = Mock(error(503, "SNAPSHOT_UNAVAILABLE", {"Retry-After": "2"}), reply(200, []))
    api.run(mock, SPORTS)
    assert mock.count == 2
    assert api.sleeps == [2.0]


def test_connection_error_redacts_key(api: Any) -> None:
    mock = Mock(httpx.LocalProtocolError(f"Illegal header value {KEY!r}"))
    with pytest.raises(OddsLinkConnectionError) as info:
        api.run(mock, SPORTS, max_retries=0)
    assert KEY not in str(info.value)
    assert "***" in str(info.value)
    assert info.value.__cause__ is None
    assert mock.count == 1


def test_key_is_stripped(api: Any) -> None:
    mock = Mock(reply(200, []))
    api.run(mock, SPORTS, api_key=f" {KEY}\n")
    assert mock.last.headers["X-API-Key"] == KEY


@pytest.mark.parametrize("bad", ["", ".", ".."])
def test_dot_segments_rejected_without_request(bad: str) -> None:
    mock = Mock(reply(200, {}))
    with OddsLink(api_key=KEY, transport=httpx.MockTransport(mock)) as c:
        with pytest.raises(ValueError, match="Invalid path segment"):
            c.odds.get("nfl", bad)
    assert mock.count == 0


def test_replay_exchange_points_replace_state() -> None:
    s = series(
        [
            [
                {"name": "ATL", "price": None, "point": 3.5, "mid_prob": 0.5},
                {"name": "CAR", "price": None, "point": -3.5, "mid_prob": 0.5},
            ],
            [
                {"name": "ATL", "price": None, "point": 4.5, "mid_prob": 0.5},
                {"name": "CAR", "price": None, "point": -4.5, "mid_prob": 0.5},
            ],
        ]
    )
    pts = oddslink.replay(s).bookmakers[0].markets[0].points
    assert [n[:2] for n in names(pts[1])] == [("ATL", 4.5), ("CAR", -4.5)]


def test_replay_keeps_team_total_sides_apart() -> None:
    s = series(
        [
            [
                {"name": "Over", "price": -110, "point": 20.5, "description": "ATL"},
                {"name": "Over", "price": -115, "point": 20.5, "description": "CAR"},
            ],
        ]
    )
    pts = oddslink.replay(s).bookmakers[0].markets[0].points
    assert len(pts[0].outcomes) == 2


@pytest.mark.parametrize("body", ["<html>", '{"error": 1}'])
def test_unreadable_200_is_an_oddslink_error(api: Any, body: str) -> None:
    mock = Mock(httpx.Response(200, text=body))
    with pytest.raises(OddsLinkError, match="Could not read the answer") as info:
        api.run(mock, SPORTS)
    assert info.value.status_code == 200
    assert mock.count == 1
