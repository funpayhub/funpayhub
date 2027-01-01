from __future__ import annotations

from typing import Literal

from conclave.platform.telegram.ui import SessionCallbackData


class SetChatTimestampToNowCallback(
    SessionCallbackData,
    identifier='app-funpay_component-telegram_extension-first_response_cache-set_now',
):
    chat_name: str


class RemoveChatFromCacheCallback(
    SessionCallbackData,
    identifier='app-funpay_component-telegram_extension-first_response_cache-remove',
):
    chat_name: str


class StartChatInputCallback(
    SessionCallbackData,
    identifier='app-funpay_component-telegram_extension-first_response_cache-start_input',
):
    action: Literal['add', 'set_time']
    chat_name: str | None = None
