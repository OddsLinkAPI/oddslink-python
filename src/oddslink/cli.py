"""``oddslink`` command line: prints API responses as JSON.

The API key comes from the ODDSLINK_API_KEY environment variable.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Optional, Sequence

from pydantic import BaseModel

from ._client import OddsLink
from ._version import __version__
from .errors import OddsLinkError


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="oddslink",
        description="Query the OddsLink API (https://oddslink.app) and print JSON. "
        "Set ODDSLINK_API_KEY first.",
    )
    p.add_argument("--version", action="version", version=f"oddslink {__version__}")
    sub = p.add_subparsers(dest="command", metavar="command")
    sub.required = True

    sub.add_parser("sports", help="list sports")
    sub.add_parser("bookmakers", help="list books and exchanges")
    markets = sub.add_parser("markets", help="list market keys")
    markets.add_argument("--sport")
    events = sub.add_parser("events", help="list upcoming fixtures")
    events.add_argument("sport")

    for name, text in (("odds", "odds for upcoming fixtures"), ("props", "player props")):
        cmd = sub.add_parser(name, help=text)
        cmd.add_argument("sport")
        cmd.add_argument(
            "--markets",
            required=name == "props",
            help="comma-separated market keys" + (" (required)" if name == "props" else ""),
        )
        cmd.add_argument("--bookmakers", help="comma-separated book keys")
        cmd.add_argument(
            "--format", dest="odds_format", choices=["american", "decimal"], help="odds format"
        )

    scores = sub.add_parser("scores", help="live and final scores")
    scores.add_argument("sport")
    scores.add_argument("--live", action="store_true", help="in-play only")
    sub.add_parser("usage", help="plan and usage for this key")
    return p


def _run(client: OddsLink, args: argparse.Namespace) -> Any:
    cmd = args.command
    if cmd == "sports":
        return client.sports.list()
    if cmd == "bookmakers":
        return client.bookmakers.list()
    if cmd == "markets":
        return client.markets.list(args.sport)
    if cmd == "events":
        return client.events.list(args.sport)
    if cmd == "odds":
        return client.odds.list(
            args.sport,
            markets=args.markets,
            bookmakers=args.bookmakers,
            odds_format=args.odds_format,
        )
    if cmd == "props":
        return client.props.list(
            args.sport, args.markets, bookmakers=args.bookmakers, odds_format=args.odds_format
        )
    if cmd == "scores":
        return client.scores.list(args.sport, live=True if args.live else None)
    if cmd == "usage":
        return client.account.usage()
    raise AssertionError(cmd)


def _plain(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json", exclude_unset=True)
    if isinstance(value, list):
        return [_plain(v) for v in value]
    return value


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _parser().parse_args(argv)
    try:
        with OddsLink() as client:
            result = _run(client, args)
    except (OddsLinkError, ValueError) as exc:
        print(f"oddslink: error: {exc}", file=sys.stderr)
        return 1
    json.dump(_plain(result), sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
