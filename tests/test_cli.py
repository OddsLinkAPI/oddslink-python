from __future__ import annotations

import functools
import json
from typing import Any

import httpx
import pytest
from conftest import KEY, Mock, error, fixture, reply

from oddslink import OddsLink, cli


def use(monkeypatch: pytest.MonkeyPatch, mock: Mock) -> None:
    monkeypatch.setenv("ODDSLINK_API_KEY", KEY)
    factory = functools.partial(OddsLink, transport=httpx.MockTransport(mock), max_retries=0)
    monkeypatch.setattr(cli, "OddsLink", factory)


def test_help(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as info:
        cli.main(["--help"])
    assert info.value.code == 0
    out = capsys.readouterr().out
    for cmd in ("sports", "bookmakers", "markets", "events", "odds", "props", "scores", "usage"):
        assert cmd in out


@pytest.mark.parametrize(
    "argv,path,params,body",
    [
        (["sports"], "/v1/sports", {}, "sports"),
        (["bookmakers"], "/v1/bookmakers", {}, "bookmakers"),
        (["markets", "--sport", "nfl"], "/v1/markets", {"sport": "nfl"}, "markets"),
        (["events", "nfl"], "/v1/sports/nfl/events", {}, "events"),
        (
            [
                "odds",
                "nfl",
                "--markets",
                "h2h,spreads",
                "--bookmakers",
                "pinnacle",
                "--format",
                "decimal",
            ],
            "/v1/sports/nfl/odds",
            {"markets": "h2h,spreads", "bookmakers": "pinnacle", "oddsFormat": "decimal"},
            "odds",
        ),
        (
            ["props", "nfl", "--markets", "player_pass_yds"],
            "/v1/sports/nfl/props",
            {"markets": "player_pass_yds"},
            "props",
        ),
        (["scores", "soccer", "--live"], "/v1/sports/soccer/scores", {"live": "true"}, "scores"),
        (["usage"], "/v1/account/usage", {}, "usage"),
    ],
)
def test_commands(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    argv: list[str],
    path: str,
    params: dict[str, str],
    body: str,
) -> None:
    mock = Mock(reply(200, fixture(body)))
    use(monkeypatch, mock)
    assert cli.main(argv) == 0
    assert mock.count == 1
    assert mock.last.url.path == path
    assert dict(mock.last.url.params) == params
    assert json.loads(capsys.readouterr().out) == fixture(body)


def test_props_needs_markets(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as info:
        cli.main(["props", "nfl"])
    assert info.value.code == 2


def test_error_goes_to_stderr_without_key(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    use(monkeypatch, Mock(error(401, "INVALID_KEY")))
    assert cli.main(["sports"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "INVALID_KEY" in captured.err
    assert KEY not in captured.err


def test_missing_key(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> Any:
    monkeypatch.delenv("ODDSLINK_API_KEY", raising=False)
    assert cli.main(["sports"]) == 1
    assert "ODDSLINK_API_KEY" in capsys.readouterr().err
