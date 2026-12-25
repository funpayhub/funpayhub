from __future__ import annotations

from conclave.platform.telegram.ui import SessionCallbackData
from conclave.platform.telegram.callback_data import CallbackData


class AskRefund(CallbackData, identifier='app.fp.ask_refund'):
    order_id: str


class Refund(SessionCallbackData, identifier='app.fp.refund'):
    order_id: str


class ReplyInChat(CallbackData, identifier='app.fp.repl_chat'):
    chat_id: int


class ReplyInReview(CallbackData, identifier='app.fp.repl_rev'):
    order_id: str
