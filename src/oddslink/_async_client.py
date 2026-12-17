"""Asynchronous OddsLink client: the same methods as ``OddsLink``, awaited.

Mirrors ``_client.py`` method for method; tests check that both expose the same
signatures.
"""

from __future__ import annotations

import asyncio
from types import TracebackType
from typing import Any, AsyncIterator, Awaitable, Callable, List, Mapping, Optional, Type, TypeVar

import httpx

from . import _http
from ._params import Devig, Fees, ListParam, TimeParam, query, require, seg
from ._replay import replay
from .errors import error_from_response
from .models import (
    BookmakerInfo,
    ClvAnswer,
    Event,
    EventOdds,
    EventProps,
    HistoricalEvent,
    HistoricalEvents,
    HistoricalOddsSeries,
    HistoricalOddsSnapshot,
    HistoricalPropsSeries,
    HistoricalPropsSnapshot,
    MarketInfo,
    PickemPayoutTable,
    ScoreRow,
    Sport,
    UsageResponse,
)
from .pagination import aiterate

T = TypeVar("T")

_sports = _http.parse_list(Sport)
_bookmakers = _http.parse_list(BookmakerInfo)
_markets = _http.parse_list(MarketInfo)
_pickem = _http.parse_list(PickemPayoutTable)
_events = _http.parse_list(Event)
_scores = _http.parse_list(ScoreRow)
_odds_list = _http.parse_list(EventOdds)
_props_list = _http.parse_list(EventProps)


class AsyncOddsLink:
    """Async client for the OddsLink API.

    ``api_key`` defaults to the ``ODDSLINK_API_KEY`` environment variable.
    Use as an async context manager, or call :meth:`close` when done.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: str = _http.DEFAULT_BASE_URL,
        timeout: float = _http.DEFAULT_TIMEOUT,
        max_retries: int = _http.DEFAULT_MAX_RETRIES,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> None:
        if max_retries < 0:
            raise ValueError("max_retries must be 0 or more")
        self.max_retries = max_retries
        self.last_rate_limit: Optional[_http.RateLimit] = None
        self._sleep: Callable[[float], Awaitable[None]] = asyncio.sleep
        self._http = httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            headers=_http.default_headers(_http.resolve_api_key(api_key)),
            timeout=timeout,
            transport=transport,
        )
        self.sports = AsyncSportsResource(self)
        self.bookmakers = AsyncBookmakersResource(self)
        self.markets = AsyncMarketsResource(self)
        self.pickem = AsyncPickemResource(self)
        self.account = AsyncAccountResource(self)
        self.events = AsyncEventsResource(self)
        self.scores = AsyncScoresResource(self)
        self.odds = AsyncOddsResource(self)
        self.props = AsyncPropsResource(self)
        self.historical = AsyncHistoricalResource(self)

    async def __aenter__(self) -> AsyncOddsLink:
        return self

    async def __aexit__(
        self,
        exc_type: Optional[Type[BaseException]],
        exc: Optional[BaseException],
        tb: Optional[TracebackType],
    ) -> None:
        await self.close()

    async def close(self) -> None:
        await self._http.aclose()

    async def _get(self, path: str, params: Mapping[str, Any], parse: Callable[[Any], T]) -> T:
        """GET with retries. Each retry re-sends exactly this one request."""
        attempt = 0
        while True:
            try:
                response = await self._http.get(path, params=query(params))
            except httpx.TransportError as exc:
                if attempt < self.max_retries:
                    await self._sleep(_http.retry_delay(attempt, None))
                    attempt += 1
                    continue
                err = _http.connection_error(exc, self._http.headers["X-API-Key"])
                if "***" in str(err):
                    raise err from None
                raise err from exc
            self.last_rate_limit = _http.RateLimit.from_headers(response.headers)
            if response.is_success:
                return _http.read_body(response, parse)
            if attempt < self.max_retries and _http.should_retry(response):
                await self._sleep(_http.retry_delay(attempt, response))
                attempt += 1
                continue
            raise error_from_response(response)


class _Resource:
    def __init__(self, client: AsyncOddsLink) -> None:
        self._c = client


class AsyncSportsResource(_Resource):
    async def list(self) -> List[Sport]:
        """Every sport key. Free."""
        return await self._c._get("/v1/sports", {}, _sports)


class AsyncBookmakersResource(_Resource):
    async def list(self) -> List[BookmakerInfo]:
        """Every book and exchange in the catalogue. Free."""
        return await self._c._get("/v1/bookmakers", {}, _bookmakers)


class AsyncMarketsResource(_Resource):
    async def list(self, sport: Optional[str] = None) -> List[MarketInfo]:
        """Market keys, optionally for one sport. Free."""
        return await self._c._get("/v1/markets", {"sport": sport}, _markets)


class AsyncPickemResource(_Resource):
    async def payouts(self) -> List[PickemPayoutTable]:
        """Pick'em payout tables. Free."""
        return await self._c._get("/v1/pickem/payouts", {}, _pickem)


class AsyncAccountResource(_Resource):
    async def usage(self) -> UsageResponse:
        """Plan, allowance and usage for this key. Free."""
        return await self._c._get("/v1/account/usage", {}, UsageResponse.model_validate)


class AsyncEventsResource(_Resource):
    async def list(
        self,
        sport: str,
        *,
        league: Optional[ListParam] = None,
        tournament: Optional[str] = None,
        commence_time_from: Optional[TimeParam] = None,
        commence_time_to: Optional[TimeParam] = None,
        date_format: Optional[str] = None,
    ) -> List[Event]:
        """Upcoming fixtures. Free."""
        params = {
            "league": league,
            "tournament": tournament,
            "commenceTimeFrom": commence_time_from,
            "commenceTimeTo": commence_time_to,
            "dateFormat": date_format,
        }
        return await self._c._get(f"/v1/sports/{seg(sport)}/events", params, _events)

    async def list_live(
        self,
        sport: str,
        *,
        league: Optional[ListParam] = None,
        tournament: Optional[str] = None,
        commence_time_from: Optional[TimeParam] = None,
        commence_time_to: Optional[TimeParam] = None,
        date_format: Optional[str] = None,
    ) -> List[Event]:
        """Fixtures in play. Growth plan and above."""
        params = {
            "league": league,
            "tournament": tournament,
            "commenceTimeFrom": commence_time_from,
            "commenceTimeTo": commence_time_to,
            "dateFormat": date_format,
        }
        return await self._c._get(f"/v1/sports/{seg(sport)}/events/live", params, _events)


class AsyncScoresResource(_Resource):
    async def list(
        self,
        sport: str,
        *,
        league: Optional[ListParam] = None,
        tournament: Optional[str] = None,
        event_ids: Optional[ListParam] = None,
        live: Optional[bool] = None,
        date_format: Optional[str] = None,
    ) -> List[ScoreRow]:
        """Live and final scores (finals from the last 7 days). Every plan; free."""
        params = {
            "league": league,
            "tournament": tournament,
            "eventIds": event_ids,
            "live": live,
            "dateFormat": date_format,
        }
        return await self._c._get(f"/v1/sports/{seg(sport)}/scores", params, _scores)


class AsyncOddsResource(_Resource):
    async def list(
        self,
        sport: str,
        *,
        markets: Optional[ListParam] = None,
        bookmakers: Optional[ListParam] = None,
        periods: Optional[ListParam] = None,
        league: Optional[ListParam] = None,
        tournament: Optional[str] = None,
        event_ids: Optional[ListParam] = None,
        commence_time_from: Optional[TimeParam] = None,
        commence_time_to: Optional[TimeParam] = None,
        odds_format: Optional[str] = None,
        devig: Optional[Devig] = None,
        fees: Optional[Fees] = None,
        date_format: Optional[str] = None,
        state: Optional[str] = None,
    ) -> List[EventOdds]:
        """Odds for upcoming fixtures. Omit ``markets`` for h2h, spreads and totals."""
        params = {
            "markets": markets,
            "bookmakers": bookmakers,
            "periods": periods,
            "league": league,
            "tournament": tournament,
            "eventIds": event_ids,
            "commenceTimeFrom": commence_time_from,
            "commenceTimeTo": commence_time_to,
            "oddsFormat": odds_format,
            "devig": devig,
            "fees": fees,
            "dateFormat": date_format,
            "state": state,
        }
        return await self._c._get(f"/v1/sports/{seg(sport)}/odds", params, _odds_list)

    async def list_live(
        self,
        sport: str,
        *,
        markets: Optional[ListParam] = None,
        bookmakers: Optional[ListParam] = None,
        periods: Optional[ListParam] = None,
        league: Optional[ListParam] = None,
        tournament: Optional[str] = None,
        event_ids: Optional[ListParam] = None,
        commence_time_from: Optional[TimeParam] = None,
        commence_time_to: Optional[TimeParam] = None,
        odds_format: Optional[str] = None,
        devig: Optional[Devig] = None,
        fees: Optional[Fees] = None,
        date_format: Optional[str] = None,
        state: Optional[str] = None,
    ) -> List[EventOdds]:
        """Odds for fixtures in play. Growth plan and above."""
        params = {
            "markets": markets,
            "bookmakers": bookmakers,
            "periods": periods,
            "league": league,
            "tournament": tournament,
            "eventIds": event_ids,
            "commenceTimeFrom": commence_time_from,
            "commenceTimeTo": commence_time_to,
            "oddsFormat": odds_format,
            "devig": devig,
            "fees": fees,
            "dateFormat": date_format,
            "state": state,
        }
        return await self._c._get(f"/v1/sports/{seg(sport)}/odds/live", params, _odds_list)

    async def get(
        self,
        sport: str,
        event_id: str,
        *,
        markets: Optional[ListParam] = None,
        bookmakers: Optional[ListParam] = None,
        periods: Optional[ListParam] = None,
        league: Optional[ListParam] = None,
        tournament: Optional[str] = None,
        odds_format: Optional[str] = None,
        devig: Optional[Devig] = None,
        fees: Optional[Fees] = None,
        date_format: Optional[str] = None,
        state: Optional[str] = None,
    ) -> EventOdds:
        """Odds for one fixture. A started fixture needs Growth or above."""
        params = {
            "markets": markets,
            "bookmakers": bookmakers,
            "periods": periods,
            "league": league,
            "tournament": tournament,
            "oddsFormat": odds_format,
            "devig": devig,
            "fees": fees,
            "dateFormat": date_format,
            "state": state,
        }
        path = f"/v1/sports/{seg(sport)}/events/{seg(event_id)}/odds"
        return await self._c._get(path, params, EventOdds.model_validate)


class AsyncPropsResource(_Resource):
    async def list(
        self,
        sport: str,
        markets: ListParam,
        *,
        bookmakers: Optional[ListParam] = None,
        periods: Optional[ListParam] = None,
        league: Optional[ListParam] = None,
        tournament: Optional[str] = None,
        event_ids: Optional[ListParam] = None,
        odds_format: Optional[str] = None,
        devig: Optional[Devig] = None,
        fees: Optional[Fees] = None,
        date_format: Optional[str] = None,
        state: Optional[str] = None,
    ) -> List[EventProps]:
        """Player props for upcoming fixtures. Growth plan and above."""
        require("markets", markets)
        params = {
            "markets": markets,
            "bookmakers": bookmakers,
            "periods": periods,
            "league": league,
            "tournament": tournament,
            "eventIds": event_ids,
            "oddsFormat": odds_format,
            "devig": devig,
            "fees": fees,
            "dateFormat": date_format,
            "state": state,
        }
        return await self._c._get(f"/v1/sports/{seg(sport)}/props", params, _props_list)

    async def list_live(
        self,
        sport: str,
        markets: ListParam,
        *,
        bookmakers: Optional[ListParam] = None,
        periods: Optional[ListParam] = None,
        league: Optional[ListParam] = None,
        tournament: Optional[str] = None,
        event_ids: Optional[ListParam] = None,
        odds_format: Optional[str] = None,
        devig: Optional[Devig] = None,
        fees: Optional[Fees] = None,
        date_format: Optional[str] = None,
        state: Optional[str] = None,
    ) -> List[EventProps]:
        """Player props for fixtures in play. Growth plan and above."""
        require("markets", markets)
        params = {
            "markets": markets,
            "bookmakers": bookmakers,
            "periods": periods,
            "league": league,
            "tournament": tournament,
            "eventIds": event_ids,
            "oddsFormat": odds_format,
            "devig": devig,
            "fees": fees,
            "dateFormat": date_format,
            "state": state,
        }
        return await self._c._get(f"/v1/sports/{seg(sport)}/props/live", params, _props_list)

    async def get(
        self,
        sport: str,
        event_id: str,
        markets: ListParam,
        *,
        bookmakers: Optional[ListParam] = None,
        periods: Optional[ListParam] = None,
        league: Optional[ListParam] = None,
        tournament: Optional[str] = None,
        odds_format: Optional[str] = None,
        devig: Optional[Devig] = None,
        fees: Optional[Fees] = None,
        date_format: Optional[str] = None,
        state: Optional[str] = None,
    ) -> EventProps:
        """Player props for one fixture. Growth plan and above."""
        require("markets", markets)
        params = {
            "markets": markets,
            "bookmakers": bookmakers,
            "periods": periods,
            "league": league,
            "tournament": tournament,
            "oddsFormat": odds_format,
            "devig": devig,
            "fees": fees,
            "dateFormat": date_format,
            "state": state,
        }
        path = f"/v1/sports/{seg(sport)}/events/{seg(event_id)}/props"
        return await self._c._get(path, params, EventProps.model_validate)


class AsyncHistoricalResource(_Resource):
    """Recorded odds. Scale plan (last 2 years) and Business (everything recorded)."""

    replay = staticmethod(replay)

    async def events(
        self,
        sport: str,
        *,
        commence_time_from: Optional[TimeParam] = None,
        commence_time_to: Optional[TimeParam] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        date_format: Optional[str] = None,
    ) -> HistoricalEvents:
        """One page of archived fixtures. Use :meth:`iter_events` to walk every page."""
        params = {
            "commenceTimeFrom": commence_time_from,
            "commenceTimeTo": commence_time_to,
            "limit": limit,
            "cursor": cursor,
            "dateFormat": date_format,
        }
        path = f"/v1/historical/sports/{seg(sport)}/events"
        return await self._c._get(path, params, HistoricalEvents.model_validate)

    def iter_events(
        self,
        sport: str,
        *,
        commence_time_from: Optional[TimeParam] = None,
        commence_time_to: Optional[TimeParam] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        date_format: Optional[str] = None,
    ) -> AsyncIterator[HistoricalEvent]:
        """Every archived fixture, following ``next_cursor`` with the same filters."""
        return aiterate(
            lambda c: self.events(
                sport,
                commence_time_from=commence_time_from,
                commence_time_to=commence_time_to,
                limit=limit,
                cursor=c,
                date_format=date_format,
            ),
            cursor,
        )

    async def odds_series(
        self,
        sport: str,
        event_id: str,
        *,
        markets: Optional[ListParam] = None,
        bookmakers: Optional[ListParam] = None,
        periods: Optional[ListParam] = None,
        stored_commence_time: Optional[TimeParam] = None,
        odds_format: Optional[str] = None,
        devig: Optional[Devig] = None,
        fees: Optional[Fees] = None,
        results: Optional[bool] = None,
        date_format: Optional[str] = None,
    ) -> HistoricalOddsSeries:
        """Every recorded price. Later points can hold only what changed: see :meth:`replay`."""
        params = {
            "markets": markets,
            "bookmakers": bookmakers,
            "periods": periods,
            "storedCommenceTime": stored_commence_time,
            "oddsFormat": odds_format,
            "devig": devig,
            "fees": fees,
            "results": results,
            "dateFormat": date_format,
        }
        path = f"/v1/historical/sports/{seg(sport)}/events/{seg(event_id)}/odds"
        return await self._c._get(path, params, HistoricalOddsSeries.model_validate)

    async def openers(
        self,
        sport: str,
        event_id: str,
        *,
        markets: Optional[ListParam] = None,
        bookmakers: Optional[ListParam] = None,
        periods: Optional[ListParam] = None,
        stored_commence_time: Optional[TimeParam] = None,
        odds_format: Optional[str] = None,
        devig: Optional[Devig] = None,
        fees: Optional[Fees] = None,
        results: Optional[bool] = None,
        date_format: Optional[str] = None,
    ) -> HistoricalOddsSnapshot:
        """The first price each book showed."""
        params = {
            "markets": markets,
            "bookmakers": bookmakers,
            "periods": periods,
            "storedCommenceTime": stored_commence_time,
            "oddsFormat": odds_format,
            "devig": devig,
            "fees": fees,
            "results": results,
            "dateFormat": date_format,
        }
        path = f"/v1/historical/sports/{seg(sport)}/events/{seg(event_id)}/openers"
        return await self._c._get(path, params, HistoricalOddsSnapshot.model_validate)

    async def closing(
        self,
        sport: str,
        event_id: str,
        *,
        markets: Optional[ListParam] = None,
        bookmakers: Optional[ListParam] = None,
        periods: Optional[ListParam] = None,
        stored_commence_time: Optional[TimeParam] = None,
        odds_format: Optional[str] = None,
        devig: Optional[Devig] = None,
        fees: Optional[Fees] = None,
        results: Optional[bool] = None,
        date_format: Optional[str] = None,
    ) -> HistoricalOddsSnapshot:
        """The last price each book showed before the fixture started."""
        params = {
            "markets": markets,
            "bookmakers": bookmakers,
            "periods": periods,
            "storedCommenceTime": stored_commence_time,
            "oddsFormat": odds_format,
            "devig": devig,
            "fees": fees,
            "results": results,
            "dateFormat": date_format,
        }
        path = f"/v1/historical/sports/{seg(sport)}/events/{seg(event_id)}/closing"
        return await self._c._get(path, params, HistoricalOddsSnapshot.model_validate)

    async def clv(
        self,
        sport: str,
        event_id: str,
        *,
        bookmaker: str,
        market: str,
        outcome: str,
        price: float,
        point: Optional[float] = None,
        period: Optional[str] = None,
        description: Optional[str] = None,
        player: Optional[str] = None,
        reference: Optional[str] = None,
        stored_commence_time: Optional[TimeParam] = None,
        odds_format: Optional[str] = None,
        date_format: Optional[str] = None,
    ) -> ClvAnswer:
        """Closing-line value of one bet against the reference book (Pinnacle by default)."""
        params = {
            "bookmaker": bookmaker,
            "market": market,
            "outcome": outcome,
            "price": price,
            "point": point,
            "period": period,
            "description": description,
            "player": player,
            "reference": reference,
            "storedCommenceTime": stored_commence_time,
            "oddsFormat": odds_format,
            "dateFormat": date_format,
        }
        path = f"/v1/historical/sports/{seg(sport)}/events/{seg(event_id)}/clv"
        return await self._c._get(path, params, ClvAnswer.model_validate)

    async def props_series(
        self,
        sport: str,
        event_id: str,
        markets: ListParam,
        *,
        bookmakers: Optional[ListParam] = None,
        periods: Optional[ListParam] = None,
        stored_commence_time: Optional[TimeParam] = None,
        odds_format: Optional[str] = None,
        results: Optional[bool] = None,
        date_format: Optional[str] = None,
    ) -> HistoricalPropsSeries:
        """Player-prop checkpoints for one fixture."""
        require("markets", markets)
        params = {
            "markets": markets,
            "bookmakers": bookmakers,
            "periods": periods,
            "storedCommenceTime": stored_commence_time,
            "oddsFormat": odds_format,
            "results": results,
            "dateFormat": date_format,
        }
        path = f"/v1/historical/sports/{seg(sport)}/events/{seg(event_id)}/props"
        return await self._c._get(path, params, HistoricalPropsSeries.model_validate)

    async def props_movement(
        self,
        sport: str,
        event_id: str,
        markets: ListParam,
        *,
        bookmakers: Optional[ListParam] = None,
        periods: Optional[ListParam] = None,
        stored_commence_time: Optional[TimeParam] = None,
        odds_format: Optional[str] = None,
        date_format: Optional[str] = None,
    ) -> HistoricalPropsSeries:
        """Every recorded player-prop price change for one fixture."""
        require("markets", markets)
        params = {
            "markets": markets,
            "bookmakers": bookmakers,
            "periods": periods,
            "storedCommenceTime": stored_commence_time,
            "oddsFormat": odds_format,
            "dateFormat": date_format,
        }
        path = f"/v1/historical/sports/{seg(sport)}/events/{seg(event_id)}/props/movement"
        return await self._c._get(path, params, HistoricalPropsSeries.model_validate)

    async def props_openers(
        self,
        sport: str,
        event_id: str,
        markets: ListParam,
        *,
        bookmakers: Optional[ListParam] = None,
        periods: Optional[ListParam] = None,
        stored_commence_time: Optional[TimeParam] = None,
        odds_format: Optional[str] = None,
        results: Optional[bool] = None,
        date_format: Optional[str] = None,
    ) -> HistoricalPropsSnapshot:
        """The first player-prop price each book showed."""
        require("markets", markets)
        params = {
            "markets": markets,
            "bookmakers": bookmakers,
            "periods": periods,
            "storedCommenceTime": stored_commence_time,
            "oddsFormat": odds_format,
            "results": results,
            "dateFormat": date_format,
        }
        path = f"/v1/historical/sports/{seg(sport)}/events/{seg(event_id)}/props/openers"
        return await self._c._get(path, params, HistoricalPropsSnapshot.model_validate)

    async def props_closing(
        self,
        sport: str,
        event_id: str,
        markets: ListParam,
        *,
        bookmakers: Optional[ListParam] = None,
        periods: Optional[ListParam] = None,
        stored_commence_time: Optional[TimeParam] = None,
        odds_format: Optional[str] = None,
        results: Optional[bool] = None,
        date_format: Optional[str] = None,
    ) -> HistoricalPropsSnapshot:
        """The last player-prop price each book showed before the fixture started."""
        require("markets", markets)
        params = {
            "markets": markets,
            "bookmakers": bookmakers,
            "periods": periods,
            "storedCommenceTime": stored_commence_time,
            "oddsFormat": odds_format,
            "results": results,
            "dateFormat": date_format,
        }
        path = f"/v1/historical/sports/{seg(sport)}/events/{seg(event_id)}/props/closing"
        return await self._c._get(path, params, HistoricalPropsSnapshot.model_validate)
