"""Keys of the futures that the FunPay handlers put into events.

Every handler that produces something other handlers may wait for (a generated response,
sent messages) resolves a future stored in the event under one of these keys.
The futures are created by :func:`~.middleware.futures_middleware` before the handlers run.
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

from typing import Any, Final
from asyncio import Future, shield, wait_for, get_running_loop

from funpaybotengine.types import Message
from hubplatform.expressions.manager import EvaluationResult


class FutureKey[T](str):
    """Key of a future in an event that knows the type of the future's result.

    It is a ``str``, so it can be used everywhere a plain key is expected
    (``event[key]``, :func:`~.utils.resolve_futures`)::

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


class AutoResponse:
    """Futures of the auto response to a command (handler ``app:funpay_component:run_command``).

    Created for every :class:`~funpaybotengine.dispatching.events.NewMessage` (and its
    subclasses). Both are ``None`` if the message is not a command: it is from a system user,
    has no text, matches no command, the command does not react to messages of this sender
    (``react_on_me`` / ``react_on_others``) or its reply is disabled.
    """

    generated_response: Final = FutureKey[EvaluationResult | None](
        'app:funpay_component:auto_response:generated_response',
    )
    """Response text of the command after evaluating its expressions.

    Set right after the evaluation, before anything is sent. An exception if the evaluation
    failed and the command does not ignore expression errors.
    """

    sent_messages: Final = FutureKey[list[Message] | None](
        'app:funpay_component:auto_response:sent_response',
    )
    """Messages sent to the chat as the response (one per text / image part; blank text parts
    are skipped, so the list can be empty).

    Set after all parts are sent. An exception if the evaluation or sending failed: then some
    parts can already be in the chat.
    """


class FirstResponse:
    """Futures of the greeting in a new chat (handler ``app:funpay_component:first_response``).

    Created for every :class:`~funpaybotengine.dispatching.events.NewMessage` (and its
    subclasses). Both are ``None`` if no greeting is sent: the chat ID is unknown, no greeting
    text is configured, the message is not from the interlocutor, the chat was greeted within
    the timeout, the chat has a new order in the same events pack (the chat is only marked as
    greeted) or the text for the viewed offer is empty.
    """

    generated_response: Final = FutureKey[EvaluationResult | None](
        'app:funpay_component:first_response:generated_response',
    )
    """Greeting text after evaluating its expressions (errors in expressions are ignored).

    Set right after the evaluation, before anything is sent.
    """

    sent_messages: Final = FutureKey[list[Message] | None](
        'app:funpay_component:first_response:sent_response',
    )
    """Messages sent to the chat as the greeting (one per text / image part).

    Set after all parts are sent. An exception if sending failed: then some parts can already
    be in the chat.
    """


class ReviewReplyInChat:
    """Futures of the reply to a review in the order chat
    (handler ``app:funpay_component:reply_in_chat``, runs as a task).

    Created for every :class:`~funpaybotengine.dispatching.events.NewReview` and
    :class:`~funpaybotengine.dispatching.events.ReviewChanged`. Both are ``None`` if no reply is
    sent: the review is left by the account itself, the order has no review or rating, or the
    chat reply is disabled for this rating and offer.
    """

    generated_response: Final = FutureKey[EvaluationResult | None](
        'app:funpay_component:review_reply:in_chat:generated_response',
    )
    """Chat reply text after evaluating its expressions (errors in expressions are ignored).

    Set right after the evaluation, before anything is sent.
    """

    sent_messages: Final = FutureKey[list[Message] | None](
        'app:funpay_component:review_reply:in_chat:sent_response',
    )
    """Messages sent to the order chat as the reply (one per text / image part).

    Set after all parts are sent. An exception if sending failed: then some parts can already
    be in the chat.
    """


class ReviewReplyInReview:
    """Futures of the reply in the review itself
    (handler ``app:funpay_component:reply_in_review``, runs as a task).

    Created for every :class:`~funpaybotengine.dispatching.events.NewReview` and
    :class:`~funpaybotengine.dispatching.events.ReviewChanged`. Both are ``None`` if no reply is
    sent: the review is left by the account itself, the order has no review or rating, or the
    review reply is disabled for this rating and offer.
    """

    generated_response: Final = FutureKey[EvaluationResult | None](
        'app:funpay_component:review_reply:in_review:generated_response',
    )
    """Review reply text after evaluating its expressions (errors in expressions are ignored).

    Set right after the evaluation, before the reply is sent.
    """

    sent: Final = FutureKey[bool | None](
        'app:funpay_component:review_reply:in_review:sent_response',
    )
    """Result of the request that replies to the review.

    Set after the request. An exception if the request failed.
    """


class AutoDelivery:
    """Futures of the goods delivery (handler ``app:funpay_component:auto_delivery``).

    Created for every :class:`~funpaybotengine.dispatching.events.NewSale`. All are ``None`` if
    nothing is delivered: no auto delivery rule matches the order description, or the rule is
    disabled or has no delivery text.

    If taking the goods from the source fails, all of them get the exception.
    """

    goods: Final = FutureKey[list[str] | None]('app:funpay_component:auto_delivery:goods')
    """Goods taken from the goods source bound to the rule. An empty list if the rule has no
    goods source.

    Set right after the goods are taken, before the delivery text is evaluated, so expressions
    (``$goods``) can use it. If the delivery then fails before any message is sent, the goods are
    returned to the source, but this future keeps them: check :attr:`sent_messages`.
    """

    generated_response: Final = FutureKey[EvaluationResult | None](
        'app:funpay_component:auto_delivery:generated_response',
    )
    """Delivery text after evaluating its expressions.

    Set right after the evaluation, before anything is sent. An exception if the evaluation
    failed.
    """

    sent_messages: Final = FutureKey[list[Message] | None](
        'app:funpay_component:auto_delivery:sent_response',
    )
    """Messages sent to the order chat with the delivery (one per text / image part).

    Set after all parts are sent. An exception if the evaluation or sending failed: then some
    parts can already be in the chat.
    """


class HandlersFuturesKeys:
    """All futures keys of the FunPay handlers, grouped by handler.

    A future that is created for an event but whose handler did not run (it was not reached)
    stays pending forever, so prefer :meth:`FutureKey.wait` with a timeout.
    """

    auto_response = AutoResponse
    first_response = FirstResponse
    review_reply_in_chat = ReviewReplyInChat
    review_reply_in_review = ReviewReplyInReview
    auto_delivery = AutoDelivery
