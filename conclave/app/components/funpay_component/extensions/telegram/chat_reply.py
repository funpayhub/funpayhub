"""Telegram handler that sends replies on FunPay notifications to FunPay chats."""

from __future__ import annotations


__all__ = ['router']

from typing import Any, Literal

from aiogram.types import Message, ReactionTypeEmoji
from aiogram.filters import Filter

from conclave.platform.telegram import Router
from conclave.platform.telegram.meta import MetaDecodeError
lazy from conclave.app.components import FunPayComponent

from .metas import FunPayChatMeta


router = Router(name='app:funpay_component:telegram_extension:chat_reply')


class ReplyToFunPayChatFilter(Filter):
    """Pass a text message that replies to a message with a FunPay chat meta.

    Gives the meta to the handler as ``meta``.
    """

    async def __call__(self, message: Message) -> Literal[False] | dict[str, Any]:
        if not isinstance(message, Message) or not message.text:
            return False
        if message.reply_to_message is None:
            return False

        try:
            meta = FunPayChatMeta.unpack(message.reply_to_message)
        except MetaDecodeError:
            return False
        if meta is None:
            return False
        return {'meta': meta}


@router.message(ReplyToFunPayChatFilter())
async def reply_in_funpay_chat(
    m: Message,
    meta: FunPayChatMeta,
    funpay_component: FunPayComponent,
) -> None:
    """Send the message text to the FunPay chat from the meta."""
    try:
        result = await funpay_component.bot.send_message(meta.chat_id, text=m.text)
    except Exception:
        # todo: error log
        await m.answer('❌ Произошла ошибка при отправке сообщения. Подробнее в логах.')
        return

    if result is not None:
        await funpay_component.mark_message_as_sent_through_app(result.id)
    await m.react(reaction=[ReactionTypeEmoji(emoji='👍')])
