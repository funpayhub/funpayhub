from __future__ import annotations

import html
from typing import TYPE_CHECKING

from pydantic import Field
from funpaybotengine.types import Message
from funpaybotengine.types.enums import BadgeType

from conclave.platform.i18n import I18nString
from conclave.platform.telegram.ui import (
    MenuSpec,
    UIRegistry,
    MenuContext,
    MenuBuildContext,
    MenuBuildingSpec,
)

from ..metas import FunPayChatMeta
from .menu_ids import NewFunPayMessageUIMenuIDs
from ..hints.ui import hint_html


if TYPE_CHECKING:
    from conclave.app.components import FunPayComponent
    from conclave.app.components.telegram_component import TelegramProperties


registry = UIRegistry()


class NewFunPayMessageMenuContext(MenuContext):
    funpay_chat_name: str
    funpay_chat_id: int
    messages: list[Message] = Field(default_factory=list)


_prefixes_by_badge_type = {
    BadgeType.AUTO_DELIVERY: '📦',
    BadgeType.SUPPORT: '🟢',
    BadgeType.NOTIFICATIONS: '🔵',
}


async def gen_user_info(msg: Message, funpay_component: FunPayComponent) -> str:
    username = msg.sender_username
    if msg.badge:
        return f'{_prefixes_by_badge_type.get(msg.badge.type, "")}{username} ({msg.badge.text})'

    prefix = '👤'
    if msg.sender_id == funpay_component.bot.userid:
        automatic = await funpay_component.is_automatic_message(msg.id)
        if automatic:
            prefix = '🤖'
        else:
            prefix = '😎'
    return f'{prefix}{username}'


@registry.add_menu_builder(
    menu_id=NewFunPayMessageUIMenuIDs.new_message,
    context_type=NewFunPayMessageMenuContext,
)
async def build_new_funpay_message_menu(
    ctx: MenuBuildContext[NewFunPayMessageMenuContext],
    funpay_component: FunPayComponent,
    telegram_properties: TelegramProperties,
) -> MenuBuildingSpec:
    menu = MenuSpec()
    if not ctx.context.messages:
        raise ValueError('No messages in context.')

    texts: list[str] = []
    for msg in ctx.context.messages:
        if msg.sender_id == 0:
            if not msg.text:
                continue

            texts.append(
                f'<blockquote><b>{html.escape(msg.text).replace("\n", "<br/>")}</b></blockquote>',
            )
            continue

        user_info = await gen_user_info(msg, funpay_component)
        user_info = f'<a href="https://funpay.com/users/{msg.sender_id}/">{user_info}</a>'
        if msg.text:
            text = html.escape(msg.text).replace('\n', '<br/>')
        elif msg.image_url:
            text = f'\n<img src="{msg.image_url}"/>'
        else:
            text = ''
        texts.append(f'<blockquote>{user_info}: {text}</blockquote>')

    menu.body_text = ''.join(texts)
    menu.footer_text = I18nString(
        f'<i>Чат: <a href="https://funpay.com/chat/?node={ctx.context.funpay_chat_id}">'
        f'{ctx.context.funpay_chat_name} ({ctx.context.funpay_chat_id})'
        f'</a></i>',
    )
    hint = hint_html(telegram_properties, 'new_message')
    if hint is not None:
        menu.footer_text += f'<br/><br/>{hint}'
    menu.metas.add(FunPayChatMeta(chat_id=ctx.context.funpay_chat_id))
    return MenuBuildingSpec(menu=menu)
