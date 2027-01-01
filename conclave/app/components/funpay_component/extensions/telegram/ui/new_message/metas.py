from __future__ import annotations


__all__ = ['FunPayChatMeta']

from conclave.platform.telegram.meta import Meta


class FunPayChatMeta(
    Meta,
    identifier='app-funpay_component-telegram_extension-new_message-chat_meta',
):
    """Links a Telegram notification to a FunPay chat."""

    chat_name: str
