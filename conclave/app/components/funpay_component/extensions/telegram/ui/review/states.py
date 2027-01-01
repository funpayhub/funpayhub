from __future__ import annotations

from dataclasses import dataclass

from conclave.platform.telegram.fsm import State


@dataclass
class EnteringReviewChatReplyState(
    State,
    identifier='app-funpay_component-telegram_extension-review-entering_review_chat_reply',
):
    chat_name: str
    session_id: str | None = None


@dataclass
class EnteringReviewReplyState(
    State,
    identifier='app-funpay_component-telegram_extension-review-entering_review_reply',
):
    order_id: str
    session_id: str | None = None
