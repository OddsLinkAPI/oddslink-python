"""Run every example script against spec fixtures (mocked, no network)."""

from __future__ import annotations

import functools
import runpy
import sys
from pathlib import Path

import httpx
import pytest
from conftest import KEY, fixture, reply

import oddslink

EXAMPLES = sorted((Path(__file__).parent.parent / "examples").glob("*.py"))

ROUTES = [
    ("/v1/historical/sports/nfl/events", "historical_events"),
    ("/odds", None),  # resolved below: series vs current odds
    ("/openers", "historical_openers"),
    ("/closing", "historical_closing"),
    ("/props", "props"),
    ("/scores", "scores"),
]


def handler(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path.startswith("/v1/historical/") and path.endswith("/odds"):
        return reply(200, fixture("historical_odds_series"))
    for suffix, name in ROUTES:
        if path.endswith(suffix) and name:
            return reply(200, fixture(name))
    if path.endswith("/odds"):
        return reply(200, fixture("odds_decimal_unix"))
    raise AssertionError(f"unexpected path {path}")


@pytest.mark.parametrize("script", EXAMPLES, ids=[p.name for p in EXAMPLES])
def test_example_runs(
    script: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("ODDSLINK_API_KEY", KEY)
    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(
        oddslink, "OddsLink", functools.partial(oddslink.OddsLink, transport=transport)
    )
    async_transport = httpx.MockTransport(handler)
    monkeypatch.setattr(
        oddslink,
        "AsyncOddsLink",
        functools.partial(oddslink.AsyncOddsLink, transport=async_transport),
    )
    monkeypatch.setattr(sys, "argv", [str(script)])
    runpy.run_path(str(script), run_name="__main__")
    assert capsys.readouterr().out.strip()
