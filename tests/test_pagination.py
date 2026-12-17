"""historical.iter_events: each page fetched once; a failed page retries only its cursor."""

from __future__ import annotations

from collections import Counter
from typing import Any, Optional

import httpx
from conftest import Mock, error, reply


def page(ids: list[str], next_cursor: Optional[str]) -> dict[str, Any]:
    return {
        "events": [
            {
                "id": f"nfl:{i}:2026-09-20",
                "sport_key": "nfl",
                "sport_title": "NFL",
                "home_team": "Home",
                "away_team": "Away",
                "commence_time": "2026-09-20T17:00:00.000Z",
                "status": "archived",
                "history_ambiguous": False,
                "stored_commence_times": ["2026-09-20T17:00:00.000Z"],
            }
            for i in ids
        ],
        "next_cursor": next_cursor,
        "archive_from": "2026-09-01T00:00:00.000Z",
    }


PAGES = {None: page(["a", "b"], "c2"), "c2": page(["c"], "c3"), "c3": page(["d"], None)}


def by_cursor(request: httpx.Request) -> httpx.Response:
    return reply(200, PAGES[request.url.params.get("cursor")])


def cursors(mock: Mock) -> Counter[Optional[str]]:
    return Counter(r.url.params.get("cursor") for r in mock.requests)


def walk(c: Any) -> Any:
    return c.historical.iter_events("nfl", commence_time_from="2026-09-01T00:00:00Z", limit=2)


def test_iterates_every_page_once(api: Any) -> None:
    mock = Mock(by_cursor)
    events = api.run(mock, walk)
    assert [e.id.split(":")[1] for e in events] == ["a", "b", "c", "d"]
    assert mock.count == 3
    assert cursors(mock) == {None: 1, "c2": 1, "c3": 1}
    for r in mock.requests:  # same filters on every page
        assert r.url.params["commenceTimeFrom"] == "2026-09-01T00:00:00Z"
        assert r.url.params["limit"] == "2"


def test_failed_page_retries_only_its_cursor(api: Any) -> None:
    failed = []

    def handler(request: httpx.Request) -> httpx.Response:
        cursor = request.url.params.get("cursor")
        if cursor == "c2" and not failed:
            failed.append(cursor)
            return error(500, "INTERNAL_ERROR")
        return by_cursor(request)

    mock = Mock(handler)
    events = api.run(mock, walk)
    assert len(events) == 4
    assert cursors(mock) == {None: 1, "c2": 2, "c3": 1}
    assert mock.count == 4
    assert [r.url.params.get("cursor") for r in mock.requests] == [None, "c2", "c2", "c3"]


def test_start_from_cursor(api: Any) -> None:
    mock = Mock(by_cursor)
    events = api.run(mock, lambda c: c.historical.iter_events("nfl", cursor="c3"))
    assert [e.id.split(":")[1] for e in events] == ["d"]
    assert cursors(mock) == {"c3": 1}


def test_one_page(api: Any) -> None:
    mock = Mock(by_cursor)
    result = api.run(mock, lambda c: c.historical.events("nfl"))
    assert result.next_cursor == "c2" and len(result.events) == 2
    assert mock.count == 1
