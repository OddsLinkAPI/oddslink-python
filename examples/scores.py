"""Final scores from the last 7 days. Every plan.

ODDSLINK_API_KEY=... python examples/scores.py nfl
"""

import sys

from oddslink import OddsLink

sport = sys.argv[1] if len(sys.argv) > 1 else "nfl"

with OddsLink() as client:
    for row in client.scores.list(sport):
        if row.score.final:
            print(f"{row.away_team} {row.score.away}, {row.home_team} {row.score.home}")
