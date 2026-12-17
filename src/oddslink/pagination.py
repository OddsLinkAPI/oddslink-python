"""Cursor pagination for ``historical.events`` (the only paginated endpoint)."""

from __future__ import annotations

from typing import AsyncIterator, Awaitable, Callable, Iterator, Optional

from .models import HistoricalEvent, HistoricalEvents

__all__ = ["aiterate", "iterate"]


def iterate(
    fetch: Callable[[Optional[str]], HistoricalEvents], cursor: Optional[str] = None
) -> Iterator[HistoricalEvent]:
    """Yield every event, fetching each page once and following ``next_cursor``."""
    while True:
        page = fetch(cursor)
        yield from page.events
        if not page.next_cursor:
            return
        cursor = page.next_cursor


async def aiterate(
    fetch: Callable[[Optional[str]], Awaitable[HistoricalEvents]], cursor: Optional[str] = None
) -> AsyncIterator[HistoricalEvent]:
    """Async version of :func:`iterate`."""
    while True:
        page = await fetch(cursor)
        for event in page.events:
            yield event
        if not page.next_cursor:
            return
        cursor = page.next_cursor
