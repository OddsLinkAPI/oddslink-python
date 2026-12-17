"""Response models for the OddsLink v1 API.

Every model keeps fields the API adds later: they are not declared here but stay
reachable as attributes and through ``model.model_extra``. Fields whose values come
from an open list (a book's ``kind``, a plan name, a period) are plain strings.
Timestamps are kept exactly as returned: an ISO string, or a number with
``date_format="unix"``.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Union

from pydantic import BaseModel, ConfigDict

Timestamp = Union[str, int, float]
"""An ISO 8601 string (default) or Unix seconds (``date_format="unix"``)."""

Price = Union[int, float]
"""An integer under ``odds_format="american"``, a decimal number above 1 under ``"decimal"``."""

__all__ = [
    "BookmakerInfo",
    "BookmakerOdds",
    "ClvAnswer",
    "Event",
    "EventOdds",
    "EventProps",
    "HistoricalBookmakerPoint",
    "HistoricalBookmakerSeries",
    "HistoricalEvent",
    "HistoricalEvents",
    "HistoricalMarketPoint",
    "HistoricalMarketSeries",
    "HistoricalOddsSeries",
    "HistoricalOddsSnapshot",
    "HistoricalOutcome",
    "HistoricalPropOutcome",
    "HistoricalPropPoint",
    "HistoricalPropSeriesRow",
    "HistoricalPropSnapshotRow",
    "HistoricalPropsSeries",
    "HistoricalPropsSnapshot",
    "League",
    "Market",
    "MarketFees",
    "MarketInfo",
    "Model",
    "Outcome",
    "PickemPayoutEntry",
    "PickemPayoutTable",
    "Price",
    "PropBookmaker",
    "PropOutcome",
    "PropRow",
    "Score",
    "ScoreRow",
    "SeriesPoint",
    "Size",
    "Sport",
    "Timestamp",
    "Tournament",
    "UsageResponse",
]


class Model(BaseModel):
    """Base for every response model: unknown fields are kept, never dropped."""

    model_config = ConfigDict(extra="allow")


# -- Catalogue ---------------------------------------------------------------


class Sport(Model):
    key: str
    group: str
    title: str
    description: str
    active: bool
    has_outrights: bool


class BookmakerInfo(Model):
    key: str
    title: str
    kind: str
    sports: List[str]
    has_player_props: bool
    player_props_sports: Optional[List[str]] = None
    size_kind: Optional[str] = None


class MarketInfo(Model):
    key: str
    description: str
    has_point: bool
    period: Optional[str] = None
    kind: Optional[str] = None
    sports: Optional[List[str]] = None
    bookmakers: Optional[List[str]] = None


class PickemPayoutEntry(Model):
    type: str
    picks: int
    pays: Dict[str, Any]


class PickemPayoutTable(Model):
    book: str
    source_url: str
    as_of: str
    entries: List[PickemPayoutEntry]
    note: str


class UsageResponse(Model):
    plan: str
    requests_allowance: Optional[int]
    requests_used_this_period: int
    period_resets_at: str
    speed_limit_per_second: int
    requests_last_second: int
    measured_at: str


# -- Fixtures and scores -------------------------------------------------------


class League(Model):
    key: str
    title: str


class Tournament(Model):
    key: str
    title: str


class Score(Model):
    home: int
    away: int
    period: Optional[str] = None
    clock: Optional[str] = None
    sets: Optional[List[Dict[str, Any]]] = None
    points: Optional[Dict[str, Any]] = None
    serving: Optional[str] = None
    updated_at: Optional[Timestamp] = None
    final: Optional[bool] = None


class Event(Model):
    id: str
    sport_key: str
    sport_title: str
    commence_time: Timestamp
    is_live: bool
    home_team: str
    away_team: str
    status: Optional[str] = None
    score: Optional[Score] = None
    status_evidence: Optional[Dict[str, Any]] = None
    league: Optional[League] = None
    tournament: Optional[Tournament] = None
    best_of: Optional[int] = None


class ScoreRow(Model):
    id: str
    sport_key: str
    commence_time: Optional[Timestamp]
    home_team: str
    away_team: str
    score: Score


# -- Odds ----------------------------------------------------------------------


class Size(Model):
    kind: str
    amount: float


class MarketFees(Model):
    basis: str
    model: str
    rate: Optional[float] = None
    rate_elsewhere: Optional[float] = None
    rate_source: Optional[str] = None
    effective: Optional[str] = None


class Outcome(Model):
    name: str
    price: Price
    description: Optional[str] = None
    point: Optional[float] = None
    main: Optional[bool] = None
    size: Optional[Size] = None
    fair_prob: Optional[float] = None
    fair_price: Optional[float] = None
    net_price: Optional[float] = None


class Market(Model):
    key: str
    last_update: Optional[Timestamp]
    outcomes: List[Outcome]
    period: Optional[str] = None
    fees: Optional[MarketFees] = None


class BookmakerOdds(Model):
    key: str
    title: str
    last_update: Optional[Timestamp]
    markets: List[Market]
    link: Optional[str] = None


class EventOdds(Event):
    bookmakers: List[BookmakerOdds]
    unmatched_bookmakers: List[str]


# -- Props ---------------------------------------------------------------------


class PropOutcome(Model):
    name: str
    price: Optional[Price] = None
    payout_multiplier: Optional[float] = None
    size: Optional[Size] = None
    fair_prob: Optional[float] = None
    fair_price: Optional[float] = None
    net_price: Optional[float] = None


class PropBookmaker(Model):
    key: str
    title: str
    last_update: Optional[Timestamp]
    link: Optional[str] = None


class PropRow(Model):
    bookmaker: PropBookmaker
    player: str
    stat: str
    outcomes: List[PropOutcome]
    player_id: Optional[str] = None
    period: Optional[str] = None
    point: Optional[float] = None
    main: Optional[bool] = None
    fees: Optional[MarketFees] = None


class EventProps(Event):
    props: List[PropRow]
    unmatched_bookmakers: List[str]


# -- History: fixtures -----------------------------------------------------------


class HistoricalEvent(Model):
    id: str
    sport_key: str
    sport_title: str
    home_team: str
    away_team: str
    commence_time: Optional[Timestamp]
    status: str
    history_ambiguous: bool
    stored_commence_times: List[Timestamp]
    league: Optional[League] = None
    tournament: Optional[Tournament] = None
    score: Optional[Score] = None


class HistoricalEvents(Model):
    events: List[HistoricalEvent]
    next_cursor: Optional[str]
    archive_from: Optional[Timestamp]


# -- History: game lines -----------------------------------------------------------


class HistoricalOutcome(Model):
    """A recorded price. Exchange and prediction-market quotes have ``price=None``
    and carry ``ask_prob`` instead. In a series, ``removed=True`` marks a price the
    book took down."""

    name: str
    price: Optional[Price]
    description: Optional[str] = None
    point: Optional[float] = None
    main: Optional[bool] = None
    size: Optional[Size] = None
    bid_prob: Optional[float] = None
    ask_prob: Optional[float] = None
    mid_prob: Optional[float] = None
    fair_prob: Optional[float] = None
    fair_price: Optional[float] = None
    net_price: Optional[float] = None
    result: Optional[str] = None
    removed: Optional[bool] = None


class SeriesPoint(Model):
    """One recorded point. In a series with change rows, only the first point per
    book and market holds the full market; later points hold only the outcomes
    that changed. Use ``historical.replay()`` to rebuild every point in full."""

    recorded_at: Optional[Timestamp]
    outcomes: List[HistoricalOutcome]
    fees: Optional[MarketFees] = None


class HistoricalMarketSeries(Model):
    key: str
    movement: str
    points: List[SeriesPoint]
    period: Optional[str] = None
    fees: Optional[MarketFees] = None


class HistoricalBookmakerSeries(Model):
    key: str
    title: str
    markets: List[HistoricalMarketSeries]


class _HistoryMetadata(Event):
    history_status: Optional[str] = None
    coverage_note: Optional[str] = None
    archive_from: Optional[Timestamp] = None


class HistoricalOddsSeries(_HistoryMetadata):
    bookmakers: List[HistoricalBookmakerSeries]
    unmatched_bookmakers: List[str]


class HistoricalMarketPoint(Model):
    key: str
    status: str
    recorded_at: Optional[Timestamp]
    outcomes: List[HistoricalOutcome]
    period: Optional[str] = None
    close_basis: Optional[str] = None
    fees: Optional[MarketFees] = None


class HistoricalBookmakerPoint(Model):
    key: str
    title: str
    markets: List[HistoricalMarketPoint]


class HistoricalOddsSnapshot(_HistoryMetadata):
    bookmakers: List[HistoricalBookmakerPoint]
    unmatched_bookmakers: List[str]


class ClvAnswer(Model):
    bet: Dict[str, Any]
    status: str
    id: Optional[str] = None
    sport_key: Optional[str] = None
    sport_title: Optional[str] = None
    commence_time: Optional[Timestamp] = None
    home_team: Optional[str] = None
    away_team: Optional[str] = None
    reference: Optional[Dict[str, Any]] = None
    closing: Optional[Dict[str, Any]] = None
    clv: Optional[float] = None
    clv_fair: Optional[float] = None


# -- History: props --------------------------------------------------------------


class HistoricalPropOutcome(PropOutcome):
    last_update: Optional[Timestamp] = None
    result: Optional[str] = None
    removed: Optional[bool] = None


class HistoricalPropPoint(Model):
    checkpoint: str
    status: str
    recorded_at: Optional[Timestamp]
    outcomes: List[HistoricalPropOutcome]
    main: Optional[bool] = None


class HistoricalPropSnapshotRow(HistoricalPropPoint):
    bookmaker: PropBookmaker
    player: str
    stat: str
    period: Optional[str] = None
    point: Optional[float] = None


class HistoricalPropSeriesRow(Model):
    bookmaker: PropBookmaker
    player: str
    stat: str
    points: List[HistoricalPropPoint]
    period: Optional[str] = None
    point: Optional[float] = None


class HistoricalPropsSnapshot(Event):
    capture_started_at: Optional[Timestamp]
    status: str
    props: List[HistoricalPropSnapshotRow]
    coverage: List[Dict[str, Any]]
    unmatched_bookmakers: List[str]


class HistoricalPropsSeries(Event):
    capture_started_at: Optional[Timestamp]
    status: str
    props: List[HistoricalPropSeriesRow]
    coverage: List[Dict[str, Any]]
    unmatched_bookmakers: List[str]
