from __future__ import annotations

from conclave.platform.telegram.ui import SessionCallbackData
from conclave.platform.telegram.callback_data import CallbackData


class AskRefundCallback(CallbackData, identifier='app.fp.ask_refund'):
    order_id: str


class RefundCallback(SessionCallbackData, identifier='app.fp.refund'):
    order_id: str


class ReplyInChatCallback(CallbackData, identifier='app.fp.repl_chat'):
    chat_name: str


class ReplyInReviewCallback(CallbackData, identifier='app.fp.repl_rev'):
    order_id: str
