"""Every endpoint: path, method, headers, and the spec example parses into its model."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable

import pytest
from conftest import KEY, Mock, fixture, reply

from oddslink import __version__, models

EID = "nfl:atlantafalcons-carolinapanthers:2026-09-20"
EID_ENC = "nfl%3Aatlantafalcons-carolinapanthers%3A2026-09-20"
H = f"/v1/historical/sports/nfl/events/{EID_ENC}"

CASES: list[tuple[str, Callable[[Any], Any], str, str, Any]] = [
    ("sports", lambda c: c.sports.list(), "/v1/sports", "sports", models.Sport),
    (
        "bookmakers",
        lambda c: c.bookmakers.list(),
        "/v1/bookmakers",
        "bookmakers",
        models.BookmakerInfo,
    ),
    ("markets", lambda c: c.markets.list("nfl"), "/v1/markets", "markets", models.MarketInfo),
    (
        "pickem",
        lambda c: c.pickem.payouts(),
        "/v1/pickem/payouts",
        "pickem_payouts",
        models.PickemPayoutTable,
    ),
    ("usage", lambda c: c.account.usage(), "/v1/account/usage", "usage", models.UsageResponse),
    ("events", lambda c: c.events.list("nfl"), "/v1/sports/nfl/events", "events", models.Event),
    (
        "events_live",
        lambda c: c.events.list_live("nfl"),
        "/v1/sports/nfl/events/live",
        "events",
        models.Event,
    ),
    (
        "scores",
        lambda c: c.scores.list("soccer"),
        "/v1/sports/soccer/scores",
        "scores",
        models.ScoreRow,
    ),
    ("odds", lambda c: c.odds.list("nfl"), "/v1/sports/nfl/odds", "odds", models.EventOdds),
    (
        "odds_unix",
        lambda c: c.odds.list("nfl"),
        "/v1/sports/nfl/odds",
        "odds_decimal_unix",
        models.EventOdds,
    ),
    (
        "odds_live",
        lambda c: c.odds.list_live("nfl"),
        "/v1/sports/nfl/odds/live",
        "odds",
        models.EventOdds,
    ),
    (
        "odds_get",
        lambda c: c.odds.get("nfl", EID),
        f"/v1/sports/nfl/events/{EID_ENC}/odds",
        "event_odds",
        models.EventOdds,
    ),
    (
        "odds_get_f5",
        lambda c: c.odds.get("nfl", EID),
        f"/v1/sports/nfl/events/{EID_ENC}/odds",
        "event_odds_f5",
        models.EventOdds,
    ),
    (
        "props",
        lambda c: c.props.list("nfl", "player_pass_yds"),
        "/v1/sports/nfl/props",
        "props",
        models.EventProps,
    ),
    (
        "props_live",
        lambda c: c.props.list_live("nfl", "player_pass_yds"),
        "/v1/sports/nfl/props/live",
        "props",
        models.EventProps,
    ),
    (
        "props_get",
        lambda c: c.props.get("nfl", EID, "player_pass_yds"),
        f"/v1/sports/nfl/events/{EID_ENC}/props",
        "event_props",
        models.EventProps,
    ),
    (
        "hist_events",
        lambda c: c.historical.events("nfl"),
        "/v1/historical/sports/nfl/events",
        "historical_events",
        models.HistoricalEvents,
    ),
    (
        "hist_series",
        lambda c: c.historical.odds_series("nfl", EID),
        f"{H}/odds",
        "historical_odds_series",
        models.HistoricalOddsSeries,
    ),
    (
        "hist_openers",
        lambda c: c.historical.openers("nfl", EID),
        f"{H}/openers",
        "historical_openers",
        models.HistoricalOddsSnapshot,
    ),
    (
        "hist_closing",
        lambda c: c.historical.closing("nfl", EID),
        f"{H}/closing",
        "historical_closing",
        models.HistoricalOddsSnapshot,
    ),
    (
        "hist_clv",
        lambda c: c.historical.clv(
            "nfl", EID, bookmaker="draftkings", market="h2h", outcome="Atlanta Falcons", price=-110
        ),
        f"{H}/clv",
        "historical_clv",
        models.ClvAnswer,
    ),
    (
        "hist_clv_none",
        lambda c: c.historical.clv(
            "nfl", EID, bookmaker="draftkings", market="h2h", outcome="Atlanta Falcons", price=-110
        ),
        f"{H}/clv",
        "historical_clv_no_close",
        models.ClvAnswer,
    ),
    (
        "hist_props",
        lambda c: c.historical.props_series("nfl", EID, "player_pass_yds"),
        f"{H}/props",
        "historical_props_series",
        models.HistoricalPropsSeries,
    ),
    (
        "hist_props_move",
        lambda c: c.historical.props_movement("nfl", EID, "player_pass_yds"),
        f"{H}/props/movement",
        "historical_props_movement",
        models.HistoricalPropsSeries,
    ),
    (
        "hist_props_open",
        lambda c: c.historical.props_openers("nfl", EID, "player_pass_yds"),
        f"{H}/props/openers",
        "historical_props_openers",
        models.HistoricalPropsSnapshot,
    ),
    (
        "hist_props_close",
        lambda c: c.historical.props_closing("nfl", EID, "player_pass_yds"),
        f"{H}/props/closing",
        "historical_props_closing",
        models.HistoricalPropsSnapshot,
    ),
]


@pytest.mark.parametrize("name,call,path,fixture_name,model", CASES, ids=[c[0] for c in CASES])
def test_endpoint(api: Any, name: str, call: Any, path: str, fixture_name: str, model: Any) -> None:
    body = fixture(fixture_name)
    mock = Mock(reply(200, body))
    result = api.run(mock, call)

    assert mock.count == 1
    req = mock.last
    assert req.method == "GET"
    assert req.url.raw_path.decode().split("?")[0] == path
    assert req.url.host == "oddslink.app"
    assert req.headers["X-API-Key"] == KEY
    assert req.headers["User-Agent"] == f"oddslink-python/{__version__}"
    assert "gzip" in req.headers["Accept-Encoding"]
    if isinstance(body, list):
        assert len(result) == len(body)
        assert all(isinstance(item, model) for item in result)
    else:
        assert isinstance(result, model)
    # Nothing the API sent is lost.
    dumped = (
        [r.model_dump(mode="json", exclude_unset=True) for r in result]
        if isinstance(result, list)
        else result.model_dump(mode="json", exclude_unset=True)
    )
    assert dumped == body


def test_odds_query_names_and_csv(api: Any) -> None:
    mock = Mock(reply(200, []))
    api.run(
        mock,
        lambda c: c.odds.list(
            "nfl",
            markets=["h2h", "spreads"],
            bookmakers="pinnacle,draftkings",
            periods=("full", "1h"),
            event_ids=[EID, "nfl:a-b:2026-09-21"],
            odds_format="decimal",
            devig=True,
            fees="taker",
            date_format="unix",
            commence_time_from=datetime(2026, 9, 20, 17, 0, tzinfo=timezone.utc),
            commence_time_to="2026-09-21T00:00:00Z",
            league=["epl", "la_liga"],
            state="nj",
        ),
    )
    assert dict(mock.last.url.params) == {
        "markets": "h2h,spreads",
        "bookmakers": "pinnacle,draftkings",
        "periods": "full,1h",
        "eventIds": f"{EID},nfl:a-b:2026-09-21",
        "oddsFormat": "decimal",
        "devig": "true",
        "fees": "taker",
        "dateFormat": "unix",
        "commenceTimeFrom": "2026-09-20T17:00:00Z",
        "commenceTimeTo": "2026-09-21T00:00:00Z",
        "league": "epl,la_liga",
        "state": "nj",
    }


def test_list_and_string_params_send_the_same_query(api: Any) -> None:
    mock = Mock(reply(200, []))
    api.run(mock, lambda c: c.odds.list("nfl", markets=["h2h", "totals"], bookmakers=["a", "b"]))
    api.run(mock, lambda c: c.odds.list("nfl", markets="h2h,totals", bookmakers="a,b"))
    assert mock.requests[0].url == mock.requests[1].url


def test_omitted_params_are_not_sent(api: Any) -> None:
    mock = Mock(reply(200, []))
    api.run(mock, lambda c: c.odds.list("nfl"))
    assert mock.last.url.query == b""


def test_history_and_scores_params(api: Any) -> None:
    mock = Mock(reply(200, fixture("historical_odds_series")), reply(200, []))
    api.run(
        mock,
        lambda c: c.historical.odds_series(
            "nfl",
            EID,
            markets="spreads",
            stored_commence_time=1790528400,
            results=True,
            devig="shin",
        ),
    )
    assert dict(mock.last.url.params) == {
        "markets": "spreads",
        "storedCommenceTime": "1790528400",
        "results": "true",
        "devig": "shin",
    }
    api.run(mock, lambda c: c.scores.list("nfl", live=False, event_ids=[EID]))
    assert dict(mock.last.url.params) == {"live": "false", "eventIds": EID}


def test_historical_events_params(api: Any) -> None:
    mock = Mock(reply(200, fixture("historical_events")))
    api.run(
        mock,
        lambda c: c.historical.events(
            "nfl", commence_time_from="2026-09-01T00:00:00Z", limit=500, cursor="abc"
        ),
    )
    assert dict(mock.last.url.params) == {
        "commenceTimeFrom": "2026-09-01T00:00:00Z",
        "limit": "500",
        "cursor": "abc",
    }


def test_clv_params(api: Any) -> None:
    mock = Mock(reply(200, fixture("historical_clv")))
    api.run(
        mock,
        lambda c: c.historical.clv(
            "nfl",
            EID,
            bookmaker="draftkings",
            market="spreads",
            outcome="Atlanta Falcons",
            price=-105,
            point=3.5,
            reference="circa",
        ),
    )
    assert dict(mock.last.url.params) == {
        "bookmaker": "draftkings",
        "market": "spreads",
        "outcome": "Atlanta Falcons",
        "price": "-105",
        "point": "3.5",
        "reference": "circa",
    }


def test_event_id_and_sport_are_url_encoded(api: Any) -> None:
    mock = Mock(reply(200, fixture("event_odds")))
    api.run(mock, lambda c: c.odds.get("nfl", "mlb:a-b:2026-09-20:g2/x y?z"))
    path = mock.last.url.raw_path.decode()
    assert path == "/v1/sports/nfl/events/mlb%3Aa-b%3A2026-09-20%3Ag2%2Fx%20y%3Fz/odds"
    assert mock.last.url.query == b""


@pytest.mark.parametrize(
    "call",
    [
        lambda c: c.props.list("nfl", ""),
        lambda c: c.props.list("nfl", []),
        lambda c: c.props.get("nfl", EID, ""),
        lambda c: c.historical.props_series("nfl", EID, []),
    ],
)
def test_props_need_markets(api: Any, call: Any) -> None:
    mock = Mock(reply(200, []))
    with pytest.raises(ValueError, match="markets"):
        api.run(mock, call)
    assert mock.count == 0


def test_base_url_override(api: Any) -> None:
    mock = Mock(reply(200, []))
    api.run(mock, lambda c: c.sports.list(), base_url="https://example.test/")
    assert str(mock.last.url) == "https://example.test/v1/sports"
