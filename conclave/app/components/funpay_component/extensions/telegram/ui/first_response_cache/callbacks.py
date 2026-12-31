from __future__ import annotations

from typing import Literal

from conclave.platform.telegram.ui import SessionCallbackData


class SetChatTimestampToNowCallback(SessionCallbackData, identifier='app.fp.frc.set_now'):
    chat_name: str


class RemoveChatFromCacheCallback(SessionCallbackData, identifier='app.fp.frc.remove'):
    chat_name: str


class StartChatInputCallback(SessionCallbackData, identifier='app.fp.frc.start_input'):
    action: Literal['add', 'set_time']
    chat_name: str | None = None
