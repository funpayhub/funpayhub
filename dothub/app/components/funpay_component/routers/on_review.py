from __future__ import annotations

from typing import Any
from asyncio import Future
from collections.abc import Callable, Awaitable

from funpaybotengine import Router
from funpaybotengine.types import Message
from funpaybotengine.dispatching import ReviewEvent
from hubplatform.expressions.manager import EvaluationResult, ExpressionsManager

from dothub.app.components.funpay_component.extensions.telegram.menu_ids import (
    MenuIDs as ExtensionMenuIDs,
)
from dothub.app.components.funpay_component.extensions.telegram.review_ui.ui import (
    ReviewNotificationContext,
)
lazy from dothub.app.components import FunPayComponent, TelegramComponent
lazy from dothub.app.components.funpay_component import FunPayProperties
lazy from dothub.app.components.funpay_component.properties.review_reply import (
    ReviewReplyNode,
    ReviewReplyRatingNode,
)

from ._utils import send_response
from ..futures import create_futures, resolve_futures


r = router = Router('app:funpay_component:on_review')


CHAT_REPLY_GENERATED = 'app:funpay_component:review_reply:in_chat:generated_response'
CHAT_REPLY_SENT = 'app:funpay_component:review_reply:in_chat:sent_response'

REVIEW_REPLY_GENERATED = 'app:funpay_component:review_reply:in_review:generated_response'
REVIEW_REPLY_SENT = 'app:funpay_component:review_reply:in_review:sent_response'

NOTIFICATIONS = 'app:funpay_component:review_notification:sent_notifications'


for _manager in (router.on_new_review, router.on_review_changed):
    _manager.manager_inner_middleware.register_middleware(
        create_futures(
            CHAT_REPLY_GENERATED,
            CHAT_REPLY_SENT,
            REVIEW_REPLY_GENERATED,
            REVIEW_REPLY_SENT,
            NOTIFICATIONS,
        ),
    )


def _is_reply_enabled(node: ReviewReplyNode, in_chat: bool) -> bool:
    return node.reply_in_chat_enabled if in_chat else node.reply_in_review_enabled


def _is_any_reply_enabled(node: ReviewReplyRatingNode, in_chat: bool) -> bool:
    """Whether the reply is enabled for the rating itself or for at least one offer."""
    return _is_reply_enabled(node, in_chat) or any(
        isinstance(i, ReviewReplyNode) and _is_reply_enabled(i, in_chat)
        for i in node.offer_overrides.persistent_subnodes.values()
    )


def make_filter(in_chat: bool) -> Callable[..., Awaitable[bool | dict[str, Any]]]:
    async def real_filter(
        event: ReviewEvent,
        funpay_props: FunPayProperties,
        funpay_component: FunPayComponent,
    ) -> bool | dict[str, Any]:
        if event.message.meta.buyer_id == funpay_component.bot.userid:
            return False

        # Do not request the order page if there is nothing to reply with.
        if not any(
            _is_any_reply_enabled(
                funpay_props.review_reply.get_typed_node([f'review_{i}'], ReviewReplyRatingNode),
                in_chat,
            )
            for i in range(1, 6)
        ):
            return False

        order_page = await event.get_order_page()
        if not order_page.review or not order_page.review.rating:
            return False

        rating_node = funpay_props.review_reply.get_typed_node(
            [f'review_{order_page.review.rating}'],
            ReviewReplyRatingNode,
        )

        # Orders have no offer ID, so the offer can only be found by its name.
        node: ReviewReplyNode | None = None
        if order_page.short_description:
            node = rating_node.offer_overrides.get_by_name(
                order_page.short_description,
                fullmatch=False,
            )
        if node is None:
            node = rating_node

        if not _is_reply_enabled(node, in_chat):
            return False

        return {'review_node': node}

    return real_filter


@router.on_new_review(
    make_filter(in_chat=True),
    name='app:funpay_component:reply_in_chat',
    outer_middlewares=[resolve_futures(CHAT_REPLY_GENERATED, CHAT_REPLY_SENT)],
    as_task=True,
)
@router.on_review_changed(
    make_filter(in_chat=True),
    name='app:funpay_component:reply_in_chat',
    outer_middlewares=[resolve_futures(CHAT_REPLY_GENERATED, CHAT_REPLY_SENT)],
    as_task=True,
)
async def reply_on_review_in_chat(
    event: ReviewEvent,
    review_node: ReviewReplyNode,
    expressions_manager: ExpressionsManager,
    funpay_component: FunPayComponent,
) -> None:
    generated: Future[EvaluationResult | None] = event[CHAT_REPLY_GENERATED]
    sent: Future[list[Message] | None] = event[CHAT_REPLY_SENT]

    response = await expressions_manager.evaluate(
        string=review_node.chat_reply_text.value,
        event=event,
        ignore_errors=True,
    )
    generated.set_result(response)

    sent.set_result([i async for i in send_response(event.message, response, funpay_component)])


@router.on_new_review(
    make_filter(in_chat=False),
    name='app:funpay_component:reply_in_review',
    outer_middlewares=[resolve_futures(REVIEW_REPLY_GENERATED, REVIEW_REPLY_SENT)],
    as_task=True,
)
@router.on_review_changed(
    make_filter(in_chat=False),
    name='app:funpay_component:reply_in_review',
    outer_middlewares=[resolve_futures(REVIEW_REPLY_GENERATED, REVIEW_REPLY_SENT)],
    as_task=True,
)
async def reply_in_review(
    event: ReviewEvent,
    review_node: ReviewReplyNode,
    expressions_manager: ExpressionsManager,
    funpay_component: FunPayComponent,
) -> None:
    generated: Future[EvaluationResult | None] = event[REVIEW_REPLY_GENERATED]
    sent: Future[bool | None] = event[REVIEW_REPLY_SENT]

    response = await expressions_manager.evaluate(
        string=review_node.review_reply_text.value,
        event=event,
        ignore_errors=True,
    )
    generated.set_result(response)

    order_page = await event.get_order_page()
    sent.set_result(await funpay_component.bot.review(order_page.order_id, response.text, 0))


async def _reply_result(
    generated: Future[EvaluationResult | None],
    sent: Future[Any],
) -> tuple[str | None, bool]:
    """Waits for a reply and returns its text and whether it failed.

    If there was nothing to reply with, returns ``(None, False)``.
    """
    try:
        response = await generated
        await sent
    except Exception:
        return None, True
    return response.text if response is not None else None, False


@router.on_new_review(as_task=True, outer_middlewares=[resolve_futures(NOTIFICATIONS)])
@router.on_review_changed(as_task=True, outer_middlewares=[resolve_futures(NOTIFICATIONS)])
async def send_notification(
    event: ReviewEvent,
    telegram_component: TelegramComponent,
) -> None:
    order_page = await event.get_order_page()

    reply, reply_errored = await _reply_result(
        event[REVIEW_REPLY_GENERATED],
        event[REVIEW_REPLY_SENT],
    )
    chat_reply, chat_reply_errored = await _reply_result(
        event[CHAT_REPLY_GENERATED],
        event[CHAT_REPLY_SENT],
    )

    tasks = telegram_component.send_menu_notification(
        notifications_channel_path=['funpay', f'review_{order_page.review.rating}'],
        menu_id=ExtensionMenuIDs.review.review_notification_menu,
        menu_context=ReviewNotificationContext(
            order_page=order_page,
            buyer_id=event.message.meta.buyer_id or 0,
            buyer_username=event.message.meta.buyer_username or '',
            app_reply=reply,
            app_reply_errored=reply_errored,
            app_chat_reply=chat_reply,
            app_chat_reply_errored=chat_reply_errored,
        ),
    )
    event[NOTIFICATIONS].set_result(tasks)
