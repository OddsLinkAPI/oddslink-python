# Changelog

## 0.1.0 (2026-12-17)

First release.

- `OddsLink` (sync) and `AsyncOddsLink` (async) clients for the OddsLink v1 API: sports,
  bookmakers, markets, pick'em payouts, account usage, fixtures, scores, odds, player props
  and history (series, openers, closing, CLV, prop history).
- Typed pydantic models that keep fields the API adds later.
- Error classes per API error code; automatic retries for `SPEED_LIMIT`, 5xx and network
  errors, honouring `Retry-After`.
- `historical.iter_events` follows `next_cursor`; `historical.replay` rebuilds the full market
  at every point of a series.
- `client.last_rate_limit` exposes the quota headers of the last response.
- `oddslink` command line tool.
