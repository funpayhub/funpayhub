from __future__ import annotations


__all__ = ['NewSaleNotificationContext', 'registry']

from typing import TYPE_CHECKING, Literal
from html import escape

from funpaybotengine.types.new_api import OrderInfo

from conclave.platform.telegram.ui import (
    Button,
    MenuSpec,
    UIRegistry,
    MenuContext,
    MenuBuildContext,
    MenuBuildingSpec,
    KeyboardBlockSpec,
)

from .menu_ids import NewSaleMenuIDs
from ..hints.ui import hint_html
from ..review.callbacks import AskRefundCallback, ReplyInChatCallback
from ..new_message.metas import FunPayChatMeta


if TYPE_CHECKING:
    from conclave.app.components.telegram_component import TelegramProperties


registry = UIRegistry()


class NewSaleNotificationContext(MenuContext):
    order: OrderInfo
    goods: list[str] | None = None
    """Goods of the auto delivery. ``None`` if the auto delivery did not take goods."""
    goods_error: Literal['failed', 'timeout'] | None = None
    """Why the goods are unknown. ``None`` if the goods are known."""


def _goods_text(ctx: NewSaleNotificationContext) -> str | None:
    """Returns the text block about the goods of the auto delivery.

    Returns ``None`` if the auto delivery took no goods.
    """
    if ctx.goods_error == 'failed':
        return '🔑 <b>Товары:</b> <i>❌ ошибка при получении товаров. Подробнее в логах.</i>'
    if ctx.goods_error == 'timeout':
        return '🔑 <b>Товары:</b> <i>⏳ автовыдача не ответила вовремя.</i>'
    if not ctx.goods:
        return None

    goods = '<br/>'.join(
        f'<code>{escape(good).replace("\n", "<br/>")}</code>' for good in ctx.goods
    )
    return f'🔑 <b>Товары ({len(ctx.goods)}):</b><blockquote>{goods}</blockquote>'


@registry.add_menu_builder(
    menu_id=NewSaleMenuIDs.new_sale_notification,
    context_type=NewSaleNotificationContext,
)
async def build_new_sale_notification(
    ctx: MenuBuildContext[NewSaleNotificationContext],
    telegram_properties: TelegramProperties,
) -> MenuBuildingSpec:
    context = ctx.context
    order = context.order
    order_url = f'https://funpay.com/orders/{order.order_uid}/'
    chat_name = order.chat.node_name
    chat_url = f'https://funpay.com/chat/?node={chat_name}'
    buyer_url = f'https://funpay.com/users/{order.buyer.user_id}/'
    amount = f'{order.amount:.2f}'.rstrip('0').rstrip('.')

    menu = MenuSpec()
    menu.header_text = f'<h3>🛒 | <a href="{order_url}">{escape(order.description)}</a></h3>'
    lines = [
        f'💰 <b>Сумма:</b> {amount} {escape(order.currency)}',
        f'📦 <b>Заказ:</b> <a href="{order_url}">#{order.order_uid}</a>',
        f'👤 <b>Покупатель:</b> <a href="{buyer_url}">{escape(order.buyer.name)}</a>',
    ]
    goods_text = _goods_text(context)
    if goods_text is not None:
        lines.append(goods_text)
    menu.body_text = '<br/>'.join(lines)
    menu.footer_text = hint_html(telegram_properties, 'new_sale') or ''

    menu.main_keyboard.append(
        KeyboardBlockSpec.prerendered_block(
            block_id='app-funpay_component-telegram_extension-new_sale-actions',
            block=[
                Button(
                    button_id='app-funpay_component-telegram_extension-new_sale-actions-reply',
                    text='💬 Ответить',
                    callback_data=ReplyInChatCallback(chat_name=chat_name),
                    hash=False,
                ),
                Button(
                    button_id='app-funpay_component-telegram_extension-new_sale-actions-refund',
                    text='💸 Возврат',
                    callback_data=AskRefundCallback(order_id=order.order_uid),
                    style='danger',
                    hash=False,
                ),
                Button(
                    button_id='app-funpay_component-telegram_extension-new_sale-actions-open_order',
                    text='🌐 Заказ',
                    url=order_url,
                ),
                Button(
                    button_id='app-funpay_component-telegram_extension-new_sale-actions-open_chat',
                    text='🗨️ Чат',
                    url=chat_url,
                ),
            ],
        ),
    )
    menu.metas.add(FunPayChatMeta(chat_name=chat_name))
    return MenuBuildingSpec(menu=menu)
