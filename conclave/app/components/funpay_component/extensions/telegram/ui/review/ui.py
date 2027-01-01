from __future__ import annotations

from typing import TYPE_CHECKING, Any
from html import escape

from funpaybotengine.types.new_api import OrderInfo

from conclave.platform.i18n import i, im
from conclave.platform.telegram.ui import (
    Button,
    MenuSpec,
    UIRegistry,
    MenuContext,
    MenuBuildContext,
    MenuBuildingSpec,
    KeyboardBlockSpec,
)

from conclave.app.components.telegram_component.ui.general.widgets import (
    cancel_button,
    confirmable_button,
)
from conclave.app.components.telegram_component.ui.general.finalizers import (
    StripAndNavigationFinalizer,
)

from .menu_ids import ReviewMenuIDs
from ..hints.ui import hint_html
from .callbacks import (
    RefundCallback,
    AskRefundCallback,
    ReplyInChatCallback,
    ReplyInReviewCallback,
)
from ..new_message.metas import FunPayChatMeta


if TYPE_CHECKING:
    from conclave.app.components.telegram_component import TelegramProperties


class ReviewNotificationContext(MenuContext):
    order: OrderInfo
    buyer_id: int
    buyer_username: str
    app_reply: str | None
    app_reply_errored: bool
    app_chat_reply: str | None
    app_chat_reply_errored: bool


class RefundMenuContext(MenuContext):
    order_id: str


registry = UIRegistry()


@registry.add_menu_builder(
    menu_id=ReviewMenuIDs.review_notification_menu,
    context_type=ReviewNotificationContext,
)
class ReviewNotificationBuilder:
    async def __call__(
        self,
        ctx: MenuBuildContext[ReviewNotificationContext],
        telegram_properties: TelegramProperties,
    ) -> MenuBuildingSpec:
        menu = MenuSpec()

        order = ctx.context.order
        if not order.review or not order.review.rating:
            raise Exception

        rating = order.review.rating
        comment = order.review.text
        order_id = order.order_uid
        order_name = order.description
        chat_name = order.chat.node_name

        menu.header_text = (
            '<h3>'
            + i(
                'app-funpay_component-telegram_extension-review_ui-notification_text',
                f'{"⭐️" * rating} за заказ '
                f' <b><a href="https://funpay.com/orders/{order_id}/">'
                f'#{order_id} <h3><i>{escape(order_name)}</i></h3></a></b>',
                {
                    'stars': '⭐️' * rating,
                    'order': f'<b><a href="https://funpay.com/orders/{order_id}/">'
                    f'#{order_id}</a></b>',
                },
            )
            + '</h3>'
        )

        comment = (
            f'<aside>{escape(comment or "")}'
            f'<cite><a href="https://funpay.com/users/{ctx.context.buyer_id}/">'
            f'{ctx.context.buyer_username}</a></cite>'
            f'</aside>'
        )

        tables = []

        if ctx.context.app_reply_errored or ctx.context.app_reply is not None:
            content = (
                i('<b><u>❌ Произошла ошибка при ответе на отзыв.</u></b>')
                if ctx.context.app_reply_errored
                else escape(ctx.context.app_reply or '')
            )
            tables.append(
                t'<table bordered>'
                t'<tr><th align="left" valign="top">{i("⭐️ Ответ на отзыв")}</th></tr>'
                t'<tr><td align="left" valign="top">{content}</td></tr>'
                t'</table>',
            )

        if ctx.context.app_chat_reply_errored or ctx.context.app_chat_reply is not None:
            content = (
                i('<b><u>❌ Произошла ошибка при ответе в чате.</u></b>')
                if ctx.context.app_chat_reply_errored
                else escape(ctx.context.app_chat_reply or '')
            )
            tables.append(
                t'<table bordered>'
                t'<tr><th align="left" valign="top">{i("💬 Ответ в чате")}</th></tr>'
                t'<tr><td align="left" valign="top">{content}</td></tr>'
                t'</table>',
            )

        details_html = ''
        if tables:
            details_html = im(
                '<hr/>',
                '<details>',
                '<summary>',
                i('🤖 Авто-ответы'),
                '</summary>',
                *tables,
                '</details>',
            )

        menu.body_text = comment + details_html
        menu.footer_text = hint_html(telegram_properties, 'new_review') or ''

        menu.main_keyboard.append(
            KeyboardBlockSpec.prerendered_block(
                block_id='app-funpay_component-telegram_extension-review-first_block',
                block=[
                    Button(
                        button_id='app-funpay_component-telegram_extension-review-first_block-reply_in_review',
                        text=i('💬 Ответить на отзыв'),
                        callback_data=ReplyInReviewCallback(order_id=order_id),
                    ),
                    Button(
                        button_id='app-funpay_component-telegram_extension-review-first_block-reply_in_chat',
                        text=i('💬 Написать в чат'),
                        callback_data=ReplyInChatCallback(chat_name=chat_name),
                    ),
                ],
            ),
        )
        menu.main_keyboard.append(
            KeyboardBlockSpec.url_button(
                block_id='app-funpay_component-telegram_extension-review-open_order',
                text='🌐 Открыть заказ',
                url=f'https://funpay.com/orders/{order_id}/',
            ),
        )

        menu.main_keyboard.append(
            KeyboardBlockSpec.callback_button(
                block_id='app-funpay_component-telegram_extension-review-refund',
                text='💸 Вернуть средства',
                callback_data=AskRefundCallback(order_id=order_id),
                style='danger',
            ),
        )
        menu.metas.add(FunPayChatMeta(chat_name=chat_name))
        return MenuBuildingSpec(menu=menu, finalizer=StripAndNavigationFinalizer())


@registry.add_menu_builder(
    menu_id=ReviewMenuIDs.refund_menu,
    context_type=RefundMenuContext,
)
class RefundMenuBuilder:
    async def __call__(self, ctx: MenuBuildContext[RefundMenuContext]) -> MenuBuildingSpec:
        menu = MenuSpec()

        menu.header_text = f'<h3>‼️ Возврат средств по заказу #{ctx.context.order_id} ‼️</h3>'

        menu.main_keyboard.append(
            KeyboardBlockSpec.prerendered_block(
                block_id='app-funpay_component-telegram_extension-review-refund',
                block=confirmable_button(
                    id='app-funpay_component-telegram_extension-review-refund',
                    ctx=ctx.context,
                    text='Вернуть',
                    style='danger',
                    cancel_buttons=5,
                    callback_data=RefundCallback(order_id=ctx.context.order_id),
                ),
            ),
        )

        menu.footer_keyboard.append(
            KeyboardBlockSpec.prerendered_block(
                block_id='app-funpay_component-telegram_extension-review-cancel',
                block=cancel_button(),
            ),
        )

        return MenuBuildingSpec(menu=menu, finalizer=StripAndNavigationFinalizer())


@registry.add_menu_builder(menu_id=ReviewMenuIDs.enter_review_reply)
@registry.add_menu_builder(menu_id=ReviewMenuIDs.enter_review_chat_reply)
async def build_menu(_: Any) -> MenuBuildingSpec:
    menu = MenuSpec()

    menu.header_text = '<h3>💬 Введите текст ответа.<h3>'
    menu.footer_keyboard.append(
        KeyboardBlockSpec.prerendered_block(
            block_id='app-funpay_component-telegram_extension-review-cancel',
            block=cancel_button(),
        ),
    )
    return MenuBuildingSpec(menu=menu, finalizer=StripAndNavigationFinalizer())
