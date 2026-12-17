"""Best Over and Under price per player and line. Needs Growth or above.

ODDSLINK_API_KEY=... python examples/props.py nfl player_pass_yds
"""

import sys
from collections import defaultdict

from oddslink import OddsLink

sport = sys.argv[1] if len(sys.argv) > 1 else "nfl"
market = sys.argv[2] if len(sys.argv) > 2 else "player_pass_yds"

with OddsLink() as client:
    for event in client.props.list(sport, markets=market, odds_format="decimal"):
        print(f"{event.away_team} @ {event.home_team}")
        lines = defaultdict(dict)  # (player_id, player, point) -> side -> (price, book)
        for row in event.props:
            key = (row.player_id or row.player, row.player, row.point)
            for outcome in row.outcomes:
                if outcome.price is None:
                    continue
                side = lines[key]
                if outcome.name not in side or outcome.price > side[outcome.name][0]:
                    side[outcome.name] = (outcome.price, row.bookmaker.key)
        for (_, player, point), sides in lines.items():
            text = ", ".join(f"{name} {price} ({book})" for name, (price, book) in sides.items())
            print(f"  {player} {point}: {text}")
