from __future__ import annotations

import asyncio
import inspect
import json
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Union

import httpx
import pytest

from oddslink import AsyncOddsLink, OddsLink

FIXTURES = Path(__file__).parent / "fixtures"
KEY = "test-key-not-a-real-key"  # placeholder; tests never reach the network


def fixture(name: str) -> Any:
    return json.loads((FIXTURES / f"{name}.json").read_text())


Reply = Union[httpx.Response, Exception]


def reply(status: int = 200, body: Any = None, headers: Optional[Dict[str, str]] = None) -> Any:
    return httpx.Response(status, json=body if body is not None else [], headers=headers or {})


def error(status: int, code: str, headers: Optional[Dict[str, str]] = None, **extra: Any) -> Any:
    body = {
        "error": {
            "code": code,
            "message": f"{code} message",
            "docs_url": f"https://oddslink.app/docs/errors/#{code.lower().replace('_', '-')}",
            "request_id": "req_test",
            **extra,
        }
    }
    return httpx.Response(status, json=body, headers=headers or {})


class Mock:
    """MockTransport handler: replies in order (the last reply repeats) or via a
    function of the request; records every request it receives."""

    def __init__(self, *replies: Union[Reply, Callable[[httpx.Request], Reply]]) -> None:
        self.replies = list(replies)
        self.requests: List[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        item = self.replies[min(len(self.requests), len(self.replies)) - 1]
        if callable(item) and not isinstance(item, (httpx.Response, Exception)):
            item = item(request)
        if isinstance(item, Exception):
            raise item
        return item

    @property
    def count(self) -> int:
        return len(self.requests)

    @property
    def last(self) -> httpx.Request:
        return self.requests[-1]


class Api:
    """Runs one test body against the sync or the async client."""

    def __init__(self, kind: str) -> None:
        self.kind = kind
        self.sleeps: List[float] = []
        self.client: Any = None

    def run(self, mock: Mock, fn: Callable[[Any], Any], **kwargs: Any) -> Any:
        kwargs.setdefault("api_key", KEY)
        if self.kind == "sync":
            with OddsLink(transport=httpx.MockTransport(mock), **kwargs) as client:
                self.client = client
                client._sleep = self.sleeps.append
                result = fn(client)
                return list(result) if inspect.isgenerator(result) else result

        async def main() -> Any:
            async with AsyncOddsLink(transport=httpx.MockTransport(mock), **kwargs) as client:
                self.client = client

                async def sleep(seconds: float) -> None:
                    self.sleeps.append(seconds)

                client._sleep = sleep
                result = fn(client)
                if hasattr(result, "__aiter__"):
                    return [item async for item in result]
                return await result

        return asyncio.run(main())


@pytest.fixture(params=["sync", "async"])
def api(request: pytest.FixtureRequest) -> Api:
    return Api(request.param)
