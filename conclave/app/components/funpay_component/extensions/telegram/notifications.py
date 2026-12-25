"""FunPay event handlers that send Telegram notifications.

The router is attached to the FunPay component router by the Telegram extension
(see :func:`.extension.make_telegram_extension`), so the notifications are sent only when the
Telegram component is installed.
"""

from __future__ import annotations


__all__ = ['router']

from typing import TYPE_CHECKING, Any, Literal
from asyncio import Future, CancelledError

from funpaybotengine import Router
from funpaybotengine.types import Message
from funpaybotengine.runner import EventsPack
from funpaybotengine.dispatching import ReviewEvent
from conclave.platform.expressions.manager import EvaluationResult
from funpaybotengine.dispatching.events import NewSale, NewMessage, ChatChanged

from conclave.app.components.telegram_component import TelegramProperties

from .menu_ids import MenuIDs as ExtensionMenuIDs
from ...futures import HandlersFuturesKeys as Keys
from .review_ui.ui import ReviewNotificationContext
from .new_sale_ui.ui import NewSaleNotificationContext
from .new_message_ui.ui import NewFunPayMessageMenuContext
from .new_message_ui.menu_ids import NewFunPayMessageUIMenuIDs


if TYPE_CHECKING:
    from conclave.app.components.funpay_component import FunPayComponent
    from conclave.app.components.telegram_component import TelegramComponent


router = Router(name='app:funpay_component:telegram_notifications')


@router.on_chat_changed(name='app:new_message_notification')
async def send_new_message_notification(
    event: ChatChanged,
    events_pack: EventsPack,
    telegram_component: TelegramComponent,
    telegram_properties: TelegramProperties,
    funpay_component: FunPayComponent,
) -> None:
    msgs: list[Message] = []
    appearance_props = telegram_properties.appearance.new_message_appearance

    automatic_msgs: set[int] = set()
    manual_msgs: set[int] = set()

    for i in events_pack.events:
        if not isinstance(i, NewMessage) or i.message.chat_id != event.chat_preview.id:
            continue

        through_app = await funpay_component.is_sent_through_app(i.message.id)
        automatic = await funpay_component.is_automatic_message(i.message.id)
        manual = through_app and not automatic
        if automatic_msgs:
            automatic_msgs.add(i.message.id)
        if manual:
            manual_msgs.add(i.message.id)

        if manual and not appearance_props.show_mine_from_hub.value:
            continue
        if automatic and not appearance_props.show_automatic.value:
            continue
        if i.message.from_me and not appearance_props.show_mine.value:
            continue
        msgs.append(i.message)

    if not msgs:
        return

    only_mine = True
    only_automatic = True
    only_mine_from_hub = True

    for i in msgs:
        manual = i.id in manual_msgs
        automatic = i.id in automatic_msgs

        only_mine &= i.from_me and not manual and not automatic
        only_mine_from_hub &= manual
        only_automatic &= automatic

    if any(
        [
            only_mine and not appearance_props.show_if_mine_only.value,
            only_automatic and not appearance_props.show_automatic_only.value,
            only_mine_from_hub and not appearance_props.show_mine_from_hub_only.value,
        ],
    ):
        return

    telegram_component.send_menu_notification(
        menu_id=NewFunPayMessageUIMenuIDs.new_message,
        menu_context=NewFunPayMessageMenuContext(
            funpay_chat_name=event.chat_preview.username,
            funpay_chat_id=event.chat_preview.id,
            messages=msgs,
        ),
        notifications_channel_path=['funpay', 'new_message'],
    )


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


@router.on_new_review(as_task=True)
@router.on_review_changed(as_task=True)
async def send_notification(
    event: ReviewEvent,
    telegram_component: TelegramComponent,
) -> None:
    order_page = await event.get_order_page()

    reply, reply_errored = await _reply_result(
        Keys.review_reply_in_review.generated_response.get(event),
        Keys.review_reply_in_review.sent.get(event),
    )
    chat_reply, chat_reply_errored = await _reply_result(
        Keys.review_reply_in_chat.generated_response.get(event),
        Keys.review_reply_in_chat.sent_messages.get(event),
    )

    telegram_component.send_menu_notification(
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


GOODS_WAIT_TIMEOUT = 60
"""Seconds to wait for the goods of the auto delivery before the new order notification."""


async def _wait_goods(
    event: NewSale,
) -> tuple[list[str] | None, Literal['failed', 'timeout'] | None]:
    """Waits for the goods of the auto delivery and returns them with an error marker.

    If the goods are unknown, returns ``(None, <reason>)``.
    """
    try:
        return await Keys.auto_delivery.goods.wait(event, timeout=GOODS_WAIT_TIMEOUT), None
    except TimeoutError:
        return None, 'timeout'
    except CancelledError:
        # The auto delivery handler was cancelled. Cancellation of this task is re-raised.
        if not Keys.auto_delivery.goods.cancelled(event):
            raise
        return None, 'failed'
    except Exception:
        return None, 'failed'


@router.on_new_sale(name='app:new_sale_notification', as_task=True)
async def send_new_sale_notification(
    event: NewSale,
    telegram_component: TelegramComponent,
) -> None:
    """Sends a notification about a new order, with the goods of the auto delivery."""
    chat_id = event.message.chat_id
    if not isinstance(chat_id, int):
        raise TypeError(f'Unexpected order chat ID: {chat_id!r}.')

    order = await event.get_order_info()
    goods, goods_error = await _wait_goods(event)

    telegram_component.send_sessionless_menu_notification(
        notifications_channel_path=['funpay', 'new_sale'],
        menu_id=ExtensionMenuIDs.new_sale.new_sale_notification,
        menu_context=NewSaleNotificationContext(
            order=order,
            chat_id=chat_id,
            goods=goods,
            goods_error=goods_error,
        ),
    )
