from __future__ import annotations

from conclave.platform.telegram.ui import SessionCallbackData
from conclave.platform.telegram.callback_data import CallbackData


# Packed without hashing, so it must fit in 64 bytes: keep the identifier short.
class AskRefundCallback(CallbackData, identifier='app.fp.ask_refund'):
    order_id: str


class RefundCallback(
    SessionCallbackData,
    identifier='app-funpay_component-telegram_extension-review-refund',
):
    order_id: str


# Packed without hashing, so it must fit in 64 bytes: keep the identifier short.
class ReplyInChatCallback(CallbackData, identifier='app.fp.repl_chat'):
    chat_name: str


class ReplyInReviewCallback(
    CallbackData,
    identifier='app-funpay_component-telegram_extension-review-reply_in_review',
):
    order_id: str
