from __future__ import annotations

from typing import Literal

from conclave.platform.telegram.ui import SessionCallbackData


class SetChatTimestampToNowCallback(SessionCallbackData, identifier='app.fp.frc.set_now'):
    chat_id: int


class RemoveChatFromCacheCallback(SessionCallbackData, identifier='app.fp.frc.remove'):
    chat_id: int


class StartChatInputCallback(SessionCallbackData, identifier='app.fp.frc.start_input'):
    action: Literal['add', 'set_time']
    chat_id: int | None = None
