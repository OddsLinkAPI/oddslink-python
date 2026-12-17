"""Rebuild the full market at every point of a historical odds series."""

from __future__ import annotations

from typing import Dict, Optional, Tuple

from .models import HistoricalOddsSeries, HistoricalOutcome


def replay(series: HistoricalOddsSeries) -> HistoricalOddsSeries:
    """Return a copy of ``series`` where every point holds the full market.

    The API sends the full market in the first point of each book and market, then
    only the outcomes that changed. This applies the points in order, matching
    outcomes by ``name``, ``point`` and ``description`` (the rule in the history guide;
    description keeps the two team-total sides apart): a changed
    outcome replaces the earlier one in place, a new name/point adds an outcome, and
    an outcome marked ``removed: true`` (the book took the price down) is dropped
    until the book shows it again. The input is not changed.

    Exchange and prediction-market quotes (``price=None`` with bid/ask/mid
    probabilities) are whole-market checkpoints, so such a point replaces the state.
    Limit: sportsbook markets recorded without change rows also send whole-market
    checkpoints, and the response does not mark them; there a line that moved away
    is carried forward from the earlier checkpoint.
    """
    out = series.model_copy(deep=True)
    for book in out.bookmakers:
        for market in book.markets:
            state: Dict[Tuple[str, Optional[float], Optional[str]], HistoricalOutcome] = {}
            for point in market.points:
                if any(_is_exchange_quote(o) for o in point.outcomes):
                    state = {}
                for outcome in point.outcomes:
                    key = (outcome.name, outcome.point, outcome.description)
                    if outcome.removed:
                        state.pop(key, None)
                    else:
                        state[key] = outcome
                point.outcomes = list(state.values())
    return out


def _is_exchange_quote(outcome: HistoricalOutcome) -> bool:
    return outcome.price is None and (
        outcome.bid_prob is not None or outcome.ask_prob is not None or outcome.mid_prob is not None
    )
