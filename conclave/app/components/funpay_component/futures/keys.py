"""Keys of the futures that the FunPay component handlers put into events.

Every handler that produces something other handlers may wait for (a generated response,
sent messages) resolves a future stored in the event under one of these keys.
These futures are premade: they are created before the event comes to the routers tree
(in the root router outer middleware).

If the handler fails, each future that is not set yet gets the exception.
If the handler is cancelled, these futures are cancelled.
If the event does not reach the handler, its futures stay pending forever: wait with a timeout.
"""

from __future__ import annotations


__all__ = [
    'AutoDelivery',
    'AutoResponse',
    'FirstResponse',
    'FutureKey',
    'HandlersFuturesKeys',
    'ReviewReplyInChat',
    'ReviewReplyInReview',
]

from typing import Final

from funpaybotengine.types import Message

from conclave.platform.expressions.manager import EvaluationResult

from conclave.app.futures import FutureKey


class AutoResponse:
    """Futures of the auto response to a command (handler ``app-funpay_component-run_command``).

    Created for every :class:`~funpaybotengine.dispatching.events.NewMessage` (and its
    subclasses). Each future resolves to ``None`` if the message was not identified as a command.
    """

    generated_response: Final = FutureKey[EvaluationResult | None](
        'app-funpay_component-auto_response-generated_response',
    )
    """Response text of the command after evaluating its expressions.

    Set before sending.
    """

    sent_messages: Final = FutureKey[list[Message] | None](
        'app-funpay_component-auto_response-sent_response',
    )
    """Messages sent to the chat as the response.

    Set after all parts are sent.
    """


class FirstResponse:
    """Futures of the greeting in a new chat (handler ``app-funpay_component-first_response``).

    Created for every :class:`~funpaybotengine.dispatching.events.NewMessage` (and its
    subclasses). Each future resolves to ``None`` if the handler decides not to send a greeting.
    """

    generated_response: Final = FutureKey[EvaluationResult | None](
        'app-funpay_component-first_response-generated_response',
    )
    """Greeting text after evaluating its expressions.

    Set before sending.
    """

    sent_messages: Final = FutureKey[list[Message] | None](
        'app-funpay_component-first_response-sent_response',
    )
    """Messages sent to the chat as the greeting.

    Set after all parts are sent.
    """


class ReviewReplyInChat:
    """Futures of the reply to a review in the order chat.

    Handler: ``app-funpay_component-reply_in_chat``.
    Created for every :class:`~funpaybotengine.dispatching.events.NewReview` and
    :class:`~funpaybotengine.dispatching.events.ReviewChanged`.
    Each future resolves to ``None`` if the handler decides not to send a reply.
    """

    generated_response: Final = FutureKey[EvaluationResult | None](
        'app-funpay_component-review_reply-in_chat-generated_response',
    )
    """Chat reply text after evaluating its expressions.

    Set before sending.
    """

    sent_messages: Final = FutureKey[list[Message] | None](
        'app-funpay_component-review_reply-in_chat-sent_response',
    )
    """Messages sent to the order chat as the reply.

    Set after all parts are sent.
    """


class ReviewReplyInReview:
    """Futures of the reply in the review (handler ``app-funpay_component-reply_in_review``).

    Created for every :class:`~funpaybotengine.dispatching.events.NewReview` and
    :class:`~funpaybotengine.dispatching.events.ReviewChanged`.
    Each future resolves to ``None`` if the handler decides not to send a reply.
    """

    generated_response: Final = FutureKey[EvaluationResult | None](
        'app-funpay_component-review_reply-in_review-generated_response',
    )
    """Review reply text after evaluating its expressions.

    Set before sending.
    """

    sent: Final = FutureKey[bool | None](
        'app-funpay_component-review_reply-in_review-sent_response',
    )
    """``True`` if the reply is posted in the review."""


class AutoDelivery:
    """Futures of the goods delivery (handler ``app-funpay_component-auto_delivery``).

    Created for every :class:`~funpaybotengine.dispatching.events.NewSale`.
    Each future resolves to ``None`` if the handler decides not to deliver anything.
    """

    goods: Final = FutureKey[list[str] | None]('app-funpay_component-auto_delivery-goods')
    """Goods taken from the goods source of the auto delivery rule.

    An empty list if the rule has no goods source.
    Set before the delivery text is evaluated.
    If the delivery fails before any message is sent, the goods go back to the source,
    but this future still holds them.
    """

    generated_response: Final = FutureKey[EvaluationResult | None](
        'app-funpay_component-auto_delivery-generated_response',
    )
    """Delivery text after evaluating its expressions.

    Set before sending.
    """

    sent_messages: Final = FutureKey[list[Message] | None](
        'app-funpay_component-auto_delivery-sent_response',
    )
    """Messages sent to the order chat with the delivery.

    Set after all parts are sent.
    """


class HandlersFuturesKeys:
    """All future keys of the FunPay component handlers, grouped by handler."""

    auto_response = AutoResponse
    first_response = FirstResponse
    review_reply_in_chat = ReviewReplyInChat
    review_reply_in_review = ReviewReplyInReview
    auto_delivery = AutoDelivery
