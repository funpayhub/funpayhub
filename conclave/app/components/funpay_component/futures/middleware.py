from __future__ import annotations


__all__ = ['EVENTS_FUTURES', 'futures_middleware']

from typing import Any
from collections.abc import Callable, Awaitable

from funpaybotengine.dispatching.events import (
    NewSale,
    NewReview,
    NewMessage,
    ReviewChanged,
)

from .keys import (
    FutureKey,
    HandlersFuturesKeys as Keys,
)


EVENTS_FUTURES: tuple[
    tuple[type[Any] | tuple[type[Any], ...], tuple[FutureKey[Any], ...]],
    ...,
] = (
    (
        NewMessage,
        (
            Keys.auto_response.generated_response,
            Keys.auto_response.sent_messages,
            Keys.first_response.generated_response,
            Keys.first_response.sent_messages,
        ),
    ),
    (
        (NewReview, ReviewChanged),
        (
            Keys.review_reply_in_chat.generated_response,
            Keys.review_reply_in_chat.sent_messages,
            Keys.review_reply_in_review.generated_response,
            Keys.review_reply_in_review.sent,
        ),
    ),
    (
        NewSale,
        (
            Keys.auto_delivery.goods,
            Keys.auto_delivery.generated_response,
            Keys.auto_delivery.sent_messages,
        ),
    ),
)


async def futures_middleware(
    next_call: Callable[..., Awaitable[Any]],
    context: dict[str, Any],
    event: Any,
) -> Any:
    """Puts a new future into the event under each key from :data:`EVENTS_FUTURES`.

    Register it as an outer middleware of the root router: then the futures exist before any
    handler starts, so a handler can await the results of the others. Each future must also be
    passed to :func:`~conclave.app.futures.resolve_futures` of the handler that sets it, otherwise
    it can stay pending forever.
    """
    for event_types, keys in EVENTS_FUTURES:
        if isinstance(event, event_types):
            for key in keys:
                key.create(event)
    return await next_call(context)
