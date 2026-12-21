from __future__ import annotations


__all__ = ['FutureKey', 'resolve_futures']

import asyncio
from typing import Any
from asyncio import Future, shield, wait_for, get_running_loop
from collections.abc import Callable, Awaitable


class FutureKey[T](str):
    """Key of a future in an event that knows the type of the future's result.

    It is a ``str``, so it can be used everywhere a plain key is expected
    (``event[key]``, :func:`resolve_futures`)::

        sent = Keys.auto_delivery.sent_messages.get(event)  # Future[list[Message] | None]
        messages = await Keys.auto_delivery.sent_messages.wait(event, timeout=10)
    """

    __slots__ = ()

    def create(self, event: Any) -> Future[T]:
        """Put a new future into the event under this key and return it."""
        future: Future[T] = get_running_loop().create_future()
        event[self] = future
        return future

    def get(self, event: Any) -> Future[T]:
        """Return the future stored in the event under this key."""
        future: Future[T] = event[self]
        return future

    async def wait(self, event: Any, timeout: float | None = None) -> T:
        """Wait for the result of the future stored in the event under this key.

        The future is shielded: a timeout or cancellation of this call does not cancel the
        future itself, so other handlers waiting for it are not affected.

        :param timeout: Seconds to wait. ``None`` waits forever.
        :raises TimeoutError: If the future is not done within ``timeout``.
        :raises Exception: The exception the future was resolved with.
        """
        return await wait_for(shield(self.get(event)), timeout)

    def done(self, event: Any) -> bool:
        """Whether the future stored in the event under this key is done."""
        return self.get(event).done()

    def set_result(self, event: Any, result: T) -> None:
        """Set the result of the future stored in the event under this key."""
        self.get(event).set_result(result)

    def set_exception(self, event: Any, exception: BaseException) -> None:
        """Resolve the future stored in the event under this key with an exception."""
        self.get(event).set_exception(exception)

    def cancel(self, event: Any, msg: Any | None = None) -> bool:
        """Cancel the future stored in the event under this key.

        :return: ``False`` if the future is already done, otherwise ``True``.
        """
        return self.get(event).cancel(msg)

    def cancelled(self, event: Any) -> bool:
        """Whether the future stored in the event under this key is cancelled."""
        return self.get(event).cancelled()

    def result(self, event: Any) -> T:
        """Return the result of the future stored in the event under this key without waiting.

        :raises InvalidStateError: If the future is not done yet.
        :raises CancelledError: If the future is cancelled.
        :raises Exception: The exception the future was resolved with.
        """
        return self.get(event).result()

    def exception(self, event: Any) -> BaseException | None:
        """Return the exception of the future stored in the event under this key without waiting.

        :raises InvalidStateError: If the future is not done yet.
        :raises CancelledError: If the future is cancelled.
        """
        return self.get(event).exception()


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
