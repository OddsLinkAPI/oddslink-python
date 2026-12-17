"""Best decimal moneyline price for each outcome across every book.

ODDSLINK_API_KEY=... python examples/best_price.py nfl
"""

import sys

from oddslink import OddsLink

sport = sys.argv[1] if len(sys.argv) > 1 else "nfl"

with OddsLink() as client:
    for event in client.odds.list(sport, markets="h2h", odds_format="decimal"):
        best = {}  # outcome name -> (price, book)
        for book in event.bookmakers:
            for market in book.markets:
                for outcome in market.outcomes:
                    if outcome.name not in best or outcome.price > best[outcome.name][0]:
                        best[outcome.name] = (outcome.price, book.title)
        print(f"{event.away_team} @ {event.home_team}")
        for name, (price, book) in best.items():
            print(f"  {name}: {price} at {book}")
