"""Pinnacle spread movement for one archived NFL game. Needs Scale or Business.

ODDSLINK_API_KEY=... python examples/line_movement.py
"""

from oddslink import OddsLink

with OddsLink() as client:
    page = client.historical.events(
        "nfl",
        commence_time_from="2026-12-11T00:00:00Z",
        commence_time_to="2026-12-17T00:00:00Z",
    )
    if not page.events:
        raise SystemExit("no archived games in that window")
    event = page.events[0]
    print(f"{event.away_team} @ {event.home_team} ({event.id})")

    series = client.historical.odds_series(
        "nfl", event.id, markets="spreads", bookmakers="pinnacle"
    )
    # Points after the first hold only what changed; replay() rebuilds each in full.
    full = client.historical.replay(series)
    for raw_book, book in zip(series.bookmakers, full.bookmakers):
        for raw_market, market in zip(raw_book.markets, book.markets):
            print(f"{book.title} {market.key} ({market.movement})")
            for raw, point in zip(raw_market.points, market.points):
                changed = ", ".join(f"{o.name} {o.point:+g} {o.price}" for o in raw.outcomes)
                print(f"  {point.recorded_at}: changed [{changed}]; {len(point.outcomes)} lines")

    opener = client.historical.openers("nfl", event.id, markets="spreads", bookmakers="pinnacle")
    closing = client.historical.closing("nfl", event.id, markets="spreads", bookmakers="pinnacle")
    for label, snap in (("open", opener), ("close", closing)):
        for book in snap.bookmakers:
            for market in book.markets:
                main = [o for o in market.outcomes if o.main is not False]
                if main:
                    print(label, ", ".join(f"{o.name} {o.point:+g} {o.price}" for o in main))
