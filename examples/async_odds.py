"""The quickstart with the async client.

ODDSLINK_API_KEY=... python examples/async_odds.py
"""

import asyncio

from oddslink import AsyncOddsLink


async def main() -> None:
    async with AsyncOddsLink() as client:
        for e in await client.odds.list("nfl", odds_format="decimal"):
            print(e.away_team, "@", e.home_team)


asyncio.run(main())
