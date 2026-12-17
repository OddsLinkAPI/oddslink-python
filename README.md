# oddslink

Official Python client for the OddsLink API: odds from 50+ sportsbooks and exchanges in one JSON API.

[![PyPI](https://img.shields.io/pypi/v/oddslink.svg)](https://pypi.org/project/oddslink/)
[![CI](https://github.com/OddsLinkAPI/oddslink-python/actions/workflows/ci.yml/badge.svg)](https://github.com/OddsLinkAPI/oddslink-python/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/OddsLinkAPI/oddslink-python/blob/main/LICENSE)

Every book is a column on one shared fixture: moneylines, spreads, totals, period markets,
player props, live and final scores, and recorded history with openers, closing lines and CLV.
Sync and async clients, typed models, automatic retries, and a small CLI.

## Install

```bash
pip install oddslink
```

Python 3.9 or newer. Get a free API key at [oddslink.app/pricing](https://oddslink.app/pricing/)
and put it in the environment:

```bash
export ODDSLINK_API_KEY=your-key
```

## Quickstart

```python
from oddslink import OddsLink

client = OddsLink()  # reads ODDSLINK_API_KEY
for e in client.odds.list("nfl", odds_format="decimal"):
    print(e.away_team, "@", e.home_team)
```

Async:

```python
import asyncio
from oddslink import AsyncOddsLink


async def main() -> None:
    async with AsyncOddsLink() as client:
        for e in await client.odds.list("nfl", odds_format="decimal"):
            print(e.away_team, "@", e.home_team)


asyncio.run(main())
```

Arguments are snake_case (`odds_format`, `event_ids`, `commence_time_from`); the client sends
the API's camelCase names. `markets`, `bookmakers`, `periods`, `event_ids` and `league` take a
list or a comma-separated string. Book keys are lowercase (`draftkings`, not `DraftKings`).
Event ids such as `nfl:atlantafalcons-carolinapanthers:2026-09-20` are opaque: store them as
returned.

## Endpoints

| Call | API path | Plan |
|---|---|---|
| `client.sports.list()` | `/v1/sports` | every plan, free |
| `client.bookmakers.list()` | `/v1/bookmakers` | every plan, free |
| `client.markets.list(sport=None)` | `/v1/markets` | every plan, free |
| `client.pickem.payouts()` | `/v1/pickem/payouts` | every plan, free |
| `client.account.usage()` | `/v1/account/usage` | every plan, free |
| `client.events.list(sport)` | `/v1/sports/{sport}/events` | every plan, free |
| `client.events.list_live(sport)` | `/v1/sports/{sport}/events/live` | Growth+ |
| `client.scores.list(sport, live=None)` | `/v1/sports/{sport}/scores` | every plan, free |
| `client.odds.list(sport)` | `/v1/sports/{sport}/odds` | every plan |
| `client.odds.list_live(sport)` | `/v1/sports/{sport}/odds/live` | Growth+ |
| `client.odds.get(sport, event_id)` | `/v1/sports/{sport}/events/{id}/odds` | every plan (in play: Growth+) |
| `client.props.list(sport, markets)` | `/v1/sports/{sport}/props` | Growth+ |
| `client.props.list_live(sport, markets)` | `/v1/sports/{sport}/props/live` | Growth+ |
| `client.props.get(sport, event_id, markets)` | `/v1/sports/{sport}/events/{id}/props` | Growth+ |
| `client.historical.events(sport)` / `iter_events(sport)` | `/v1/historical/sports/{sport}/events` | Scale, Business |
| `client.historical.odds_series(sport, event_id)` | `.../events/{id}/odds` | Scale, Business |
| `client.historical.openers(sport, event_id)` | `.../events/{id}/openers` | Scale, Business |
| `client.historical.closing(sport, event_id)` | `.../events/{id}/closing` | Scale, Business |
| `client.historical.clv(sport, event_id, bookmaker=, market=, outcome=, price=)` | `.../events/{id}/clv` | Scale, Business |
| `client.historical.props_series(sport, event_id, markets)` | `.../events/{id}/props` | Scale, Business |
| `client.historical.props_movement(sport, event_id, markets)` | `.../events/{id}/props/movement` | Scale, Business |
| `client.historical.props_openers(sport, event_id, markets)` | `.../events/{id}/props/openers` | Scale, Business |
| `client.historical.props_closing(sport, event_id, markets)` | `.../events/{id}/props/closing` | Scale, Business |

Every keyword the API accepts is a keyword argument: `markets`, `bookmakers`, `periods`
(`"1h,1q"`, `"full,1h"`, `"all"`), `odds_format` (`"american"` or `"decimal"`), `devig`
(`True` or `"power"`, `"multiplicative"`, `"shin"`, `"additive"`), `fees` (`"taker"`),
`date_format` (`"iso"` or `"unix"`), `league`, `tournament`, `event_ids`,
`commence_time_from` / `commence_time_to` (ISO string or `datetime`), `results=True` on
history, `stored_commence_time` on history. Timestamps are returned as the API sends them.

Responses are [pydantic](https://docs.pydantic.dev) models. Fields the API adds later are
kept: read them as attributes or from `model.model_extra`. Values from open lists (a book's
`kind`, a plan, a period) are plain strings, so a new value never breaks your code.

## Examples

Runnable versions are in [`examples/`](https://github.com/OddsLinkAPI/oddslink-python/tree/main/examples).

### Best price across books

```python
from oddslink import OddsLink

client = OddsLink()
for event in client.odds.list("nfl", markets="h2h", odds_format="decimal"):
    best = {}  # outcome name -> (price, book)
    for book in event.bookmakers:
        for market in book.markets:
            for outcome in market.outcomes:
                if outcome.name not in best or outcome.price > best[outcome.name][0]:
                    best[outcome.name] = (outcome.price, book.title)
    print(f"{event.away_team} @ {event.home_team}")
    for name, (price, book) in best.items():
        print(f"  {name}: {price} at {book}")
```

### Line movement (Scale or Business)

```python
from oddslink import OddsLink

client = OddsLink()
page = client.historical.events(
    "nfl",
    commence_time_from="2026-09-01T00:00:00Z",
    commence_time_to="2026-09-30T00:00:00Z",
)
event = page.events[0]
series = client.historical.odds_series("nfl", event.id, markets="spreads", bookmakers="pinnacle")
for book in series.bookmakers:
    for market in book.markets:
        for point in market.points:
            moves = ", ".join(f"{o.name} {o.point:+g} {o.price}" for o in point.outcomes)
            print(point.recorded_at, moves)

# Or just the first and last price:
opener = client.historical.openers("nfl", event.id, markets="spreads", bookmakers="pinnacle")
closing = client.historical.closing("nfl", event.id, markets="spreads", bookmakers="pinnacle")
```

Series points are deltas. For each book and market, the first point holds the full market;
later points hold only the outcomes that changed (a price, point or size), each with its own
values. A price the book took down arrives as an outcome with `price: None` and
`removed: True`. To get the full market at every point, use `client.historical.replay(series)`:
it applies the points in order, matching outcomes by `name`, `point` and `description`, as the
[history guide](https://oddslink.app/docs/guides/history/) describes. A new line (a new
`point`) is added next to the old one; the old one leaves only when the API marks it
`removed`. Exchange and prediction-market points are whole markets and replace the state.
Some sportsbook markets are also sent as whole-market checkpoints without being marked as
such; there a line that moved away stays in the rebuilt market.

```python
full = client.historical.replay(series)
for point in full.bookmakers[0].markets[0].points:
    print(point.recorded_at, len(point.outcomes), "outcomes")
```

`historical.events` returns one page (`events`, `next_cursor`). To walk every page with the
same filters, use `client.historical.iter_events("nfl", commence_time_from=...)`.

If a fixture id matches more than one stored kickoff, history calls raise
`AmbiguousEventError`; retry with `stored_commence_time=` set to one of
`err.stored_commence_times`.

### Player props (Growth or above)

```python
from collections import defaultdict
from oddslink import OddsLink

client = OddsLink()
for event in client.props.list("nfl", markets="player_pass_yds", odds_format="decimal"):
    lines = defaultdict(dict)  # (player_id, point) -> side -> (price, book)
    for row in event.props:
        key = (row.player_id or row.player, row.point)
        for outcome in row.outcomes:
            if outcome.price is None:
                continue
            side = lines[key]
            if outcome.name not in side or outcome.price > side[outcome.name][0]:
                side[outcome.name] = (outcome.price, row.bookmaker.key)
    for (player, point), sides in lines.items():
        print(event.home_team, player, point, sides)
```

### Scores (every plan)

```python
from oddslink import OddsLink

client = OddsLink()
for row in client.scores.list("nfl"):
    if row.score.final:
        print(f"{row.away_team} {row.score.away}, {row.home_team} {row.score.home}")
```

`scores.list` returns live and final scores (finals from the last 7 days). Pass `live=True`
for in-play rows only.

## Errors and retries

Every error is an `oddslink.OddsLinkError` with `status_code`, `code`, `message`,
`request_id`, `docs_url`, `details` and `headers`.

| HTTP | Codes | Exception |
|---|---|---|
| 400 | `BAD_REQUEST`, `INVALID_PARAMETER` | `BadRequestError` |
| 401 | `MISSING_KEY`, `INVALID_KEY` | `AuthenticationError` |
| 403 | `PLAN_REQUIRED` | `PlanRequiredError` (`.current_plan`, `.required_plan`) |
| 404 | `UNKNOWN_SPORT`, `UNKNOWN_EVENT`, `NOT_FOUND` | `NotFoundError` |
| 409 | `AMBIGUOUS_EVENT` | `AmbiguousEventError` (`.stored_commence_times`) |
| 422 | `VALIDATION_ERROR`, `INVALID_MARKET`, `INVALID_CURSOR`, ... | `ValidationError` |
| 422 | `INVALID_BOOKMAKER` | `InvalidBookmakerError` (`.valid_bookmakers`) |
| 429 | `SPEED_LIMIT` | `RateLimitError` (retried) |
| 429 | `ALLOWANCE_SPENT` | `AllowanceSpentError` (not retried) |
| 503 | `ODDS_UNAVAILABLE` and any other 503 | `OddsUnavailableError` (retried) |
| 5xx | `INTERNAL_ERROR`, ... | `ServerError` (500, 502, 504 retried) |
| none | network error or timeout | `OddsLinkConnectionError` (retried) |

```python
from oddslink import OddsLink, PlanRequiredError

client = OddsLink(max_retries=5, timeout=60)  # defaults: 3 retries, 30 s
try:
    client.props.list("nfl", markets="player_pass_yds")
except PlanRequiredError as err:
    print(f"needs {err.required_plan}, you have {err.current_plan}")
```

A retry waits for the `Retry-After` header when the API sends one, otherwise 0.5 s, 1 s,
2 s, ... with a little jitter (capped at 30 s; any single wait is capped at 60 s). Set
`max_retries=0` to turn retries off. Error reference: [oddslink.app/docs/errors](https://oddslink.app/docs/errors/).

## Plans and usage

```python
usage = client.account.usage()
print(usage.plan, usage.requests_used_this_period, "/", usage.requests_allowance)

client.odds.list("nfl")
print(client.last_rate_limit)  # quota headers from the last response
```

`client.last_rate_limit` holds the last response's `X-RateLimit-*`, `X-Request-Id` and
`x-requests-used` / `x-requests-remaining` / `x-requests-last` headers (None where a response
did not carry one).

- Free: 1,000 requests a month, pre-match odds. Paid plans: Starter, Growth, Scale, Business.
- In-play odds (the `list_live` calls, or a started fixture by id) and player props: Growth and up.
- History, `results=True` and CLV: Scale (last 2 years) and Business (everything recorded).
- Scores: every plan.
- Only calls that return prices (odds, props, history) count as requests. Sports, bookmakers,
  markets, fixtures, scores and account calls are free.

Current prices and limits: [oddslink.app/pricing](https://oddslink.app/pricing/).

## CLI

```bash
oddslink sports
oddslink bookmakers
oddslink markets --sport nfl
oddslink events nfl
oddslink odds nfl --markets h2h,spreads --bookmakers pinnacle,draftkings --format decimal
oddslink props nfl --markets player_pass_yds
oddslink scores nfl --live
oddslink usage
```

Prints JSON. Reads `ODDSLINK_API_KEY`. Exits non-zero on an error, with the message on stderr.

## Links

- Website: [oddslink.app](https://oddslink.app)
- Docs: [oddslink.app/docs](https://oddslink.app/docs/)
- API reference: [oddslink.app/docs/api-reference](https://oddslink.app/docs/api-reference/)
- Errors: [oddslink.app/docs/errors](https://oddslink.app/docs/errors/)
- Free API key: [oddslink.app/pricing](https://oddslink.app/pricing/)
- JavaScript/TypeScript client: [OddsLinkAPI/oddslink-js](https://github.com/OddsLinkAPI/oddslink-js) (`npm install oddslink`)

## License

MIT. See [LICENSE](https://github.com/OddsLinkAPI/oddslink-python/blob/main/LICENSE).
