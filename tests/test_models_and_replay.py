from __future__ import annotations

import copy
import inspect
from typing import Any

import pytest
from conftest import Mock, fixture, reply

import oddslink
from oddslink import AsyncOddsLink, OddsLink, _async_client, _client, models


def test_unknown_fields_are_kept(api: Any) -> None:
    body = copy.deepcopy(fixture("odds"))
    outcome = body[0]["bookmakers"][0]["markets"][0]["outcomes"][0]
    outcome.update({"sid": "abc123", "market_sid": "m9", "link": "https://book.example/slip"})
    body[0]["new_event_field"] = {"nested": [1, 2]}
    result = api.run(Mock(reply(200, body)), lambda c: c.odds.list("nfl"))
    got = result[0].bookmakers[0].markets[0].outcomes[0]
    assert got.model_extra == {
        "sid": "abc123",
        "market_sid": "m9",
        "link": "https://book.example/slip",
    }
    assert got.sid == "abc123"
    assert result[0].new_event_field == {"nested": [1, 2]}
    assert result[0].model_dump(mode="json", exclude_unset=True) == body[0]


def test_open_lists_accept_new_values() -> None:
    book = models.BookmakerInfo.model_validate(
        {**fixture("bookmakers")[0], "kind": "brand_new_kind", "size_kind": "contracts"}
    )
    assert book.kind == "brand_new_kind"
    usage = models.UsageResponse.model_validate({**fixture("usage"), "plan": "enterprise_plus"})
    assert usage.plan == "enterprise_plus"


def test_prices_keep_their_type() -> None:
    american = models.EventOdds.model_validate(fixture("odds")[0])
    decimal = models.EventOdds.model_validate(fixture("odds_decimal_unix")[0])
    assert isinstance(american.bookmakers[0].markets[0].outcomes[0].price, int)
    assert isinstance(decimal.bookmakers[0].markets[0].outcomes[0].price, float)
    assert isinstance(decimal.commence_time, int)  # unix timestamps stay numbers


def test_exchange_quote_with_null_price() -> None:
    o = models.HistoricalOutcome.model_validate(
        {"name": "Yes", "price": None, "bid_prob": None, "ask_prob": 0.52, "mid_prob": None}
    )
    assert o.price is None and o.ask_prob == 0.52


# -- historical.replay ---------------------------------------------------------------


def series(points: list[list[dict[str, Any]]]) -> models.HistoricalOddsSeries:
    body = fixture("historical_odds_series")
    body["bookmakers"][0]["markets"] = [
        {
            "key": "spreads",
            "movement": "recorded",
            "points": [
                {"recorded_at": f"2026-09-1{i}T00:00:00.000Z", "outcomes": outs}
                for i, outs in enumerate(points)
            ],
        }
    ]
    return models.HistoricalOddsSeries.model_validate(body)


def names(point: models.SeriesPoint) -> list[tuple[str, Any, Any]]:
    return [(o.name, o.point, o.price) for o in point.outcomes]


def test_replay_rebuilds_full_market_from_deltas() -> None:
    first = [
        {"name": "ATL", "price": -110, "point": 3.0},
        {"name": "CAR", "price": -110, "point": -3.0},
        {"name": "ATL", "price": 120, "point": 1.5},
        {"name": "CAR", "price": -140, "point": -1.5},
    ]
    s = series(
        [
            first,
            [{"name": "ATL", "price": -105, "point": 3.0}],  # one changed outcome
            [
                {"name": "ATL", "price": 150, "point": 0.5},
                {"name": "CAR", "price": -170, "point": -0.5},
            ],
            [{"name": "CAR", "price": None, "point": -1.5, "removed": True}],  # taken down
            [{"name": "CAR", "price": -150, "point": -1.5}],  # shown again
        ]
    )
    before = s.model_dump()
    full = oddslink.replay(s)
    pts = full.bookmakers[0].markets[0].points
    assert names(pts[0]) == [
        ("ATL", 3.0, -110),
        ("CAR", -3.0, -110),
        ("ATL", 1.5, 120),
        ("CAR", -1.5, -140),
    ]
    assert names(pts[1]) == [
        ("ATL", 3.0, -105),
        ("CAR", -3.0, -110),
        ("ATL", 1.5, 120),
        ("CAR", -1.5, -140),
    ]
    assert len(pts[2].outcomes) == 6
    assert ("CAR", -1.5, -140) not in names(pts[3]) and len(pts[3].outcomes) == 5
    assert ("CAR", -1.5, -150) in names(pts[4]) and len(pts[4].outcomes) == 6
    assert [p.recorded_at for p in pts] == [
        p.recorded_at for p in s.bookmakers[0].markets[0].points
    ]
    assert s.model_dump() == before  # input untouched


def test_replay_is_on_the_client_too() -> None:
    assert OddsLink(api_key="x").historical.replay is oddslink.replay
    assert AsyncOddsLink(api_key="x").historical.replay is oddslink.replay


def test_replay_spec_example_new_rung_adds_outcomes() -> None:
    # The spec example's second point moves the line 3.0 -> 2.5 with no removal
    # record. Matching by name and point (the documented rule), the 2.5 rung is
    # added and the 3.0 rung stays.
    s = models.HistoricalOddsSeries.model_validate(fixture("historical_odds_series"))
    full = oddslink.replay(s)
    spreads, totals, h2h = full.bookmakers[0].markets
    assert names(spreads.points[1]) == [
        ("Atlanta Falcons", 3.0, -110),
        ("Carolina Panthers", -3.0, -110),
        ("Atlanta Falcons", 2.5, 100),
        ("Carolina Panthers", -2.5, -120),
    ]
    assert totals.model_dump() == s.bookmakers[0].markets[1].model_dump()
    assert h2h.points == []


# -- sync and async expose the same API ------------------------------------------------


def _public_methods(cls: type) -> dict[str, inspect.Signature]:
    return {
        n: inspect.signature(f)
        for n, f in inspect.getmembers(cls, inspect.isfunction)
        if not n.startswith("_")
    }


RESOURCES = [
    "Sports",
    "Bookmakers",
    "Markets",
    "Pickem",
    "Account",
    "Events",
    "Scores",
    "Odds",
    "Props",
    "Historical",
]


@pytest.mark.parametrize("name", RESOURCES)
def test_sync_and_async_signatures_match(name: str) -> None:
    sync_cls = getattr(_client, f"{name}Resource")
    async_cls = getattr(_async_client, f"Async{name}Resource")
    sync_sigs, async_sigs = _public_methods(sync_cls), _public_methods(async_cls)
    assert sync_sigs.keys() == async_sigs.keys()
    for method, sig in sync_sigs.items():
        other = async_sigs[method]
        assert list(sig.parameters) == list(other.parameters), method
        for p in sig.parameters.values():
            q = other.parameters[p.name]
            assert (p.kind, p.default, p.annotation) == (q.kind, q.default, q.annotation), method
        if method not in ("replay", "iter_events"):
            assert inspect.iscoroutinefunction(getattr(async_cls, method)), method


def test_client_signatures_match() -> None:
    a = inspect.signature(OddsLink.__init__).parameters
    b = inspect.signature(AsyncOddsLink.__init__).parameters
    assert list(a) == list(b)
