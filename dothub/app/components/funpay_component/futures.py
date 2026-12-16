"""Futures that handlers put into events, so that other handlers can await their results."""

from __future__ import annotations


__all__ = [
    'create_futures',
    'resolve_futures',
]

import asyncio
from typing import Any
from collections.abc import Callable, Awaitable


def create_futures(*keys: str) -> Callable[..., Awaitable[Any]]:
    """Makes a manager inner middleware that puts a new future into the event under each key.

    The futures exist before the first handler of the manager starts, so any handler can await
    the results of the others. Each future must also be passed to :func:`resolve_futures` of
    the handler that sets it, otherwise it can stay pending forever.
    # """

    async def middleware(
        next_call: Callable[..., Awaitable[Any]],
        context: dict[str, Any],
        event: Any,
    ) -> Any:
        for key in keys:
            event[key] = asyncio.get_running_loop().create_future()
        return await next_call(context)

    return middleware


def resolve_futures(*keys: str) -> Callable[..., Awaitable[Any]]:
    """Makes a handler outer middleware that resolves the futures the handler left pending.

    - If the handler or its filter raised an exception, the futures get this exception.
    - If the handler was cancelled, the futures are cancelled.
    - Otherwise the handler had nothing to do, and the result of the futures is ``None``.
    """

    async def middleware(
        next_call: Callable[..., Awaitable[Any]],
        context: dict[str, Any],
        event: Any,
    ) -> Any:
        futures: list[asyncio.Future[Any]] = [event[key] for key in keys]
        try:
            result = await next_call(context)
        except asyncio.CancelledError:
            for future in futures:
                future.cancel()
            raise
        except Exception as e:
            for future in futures:
                if not future.done():
                    future.set_exception(e)
                    # Marks the exception as retrieved. Otherwise asyncio logs an error
                    # if nobody awaits the future.
                    future.exception()
            raise

        for future in futures:
            if not future.done():
                future.set_result(None)
        return result

    return middleware
