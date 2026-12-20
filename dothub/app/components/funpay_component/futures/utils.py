"""Helper that resolves the futures of a handler after it finishes."""

from __future__ import annotations


__all__ = ['resolve_futures']

import asyncio
from typing import Any
from collections.abc import Callable, Awaitable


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
