from __future__ import annotations


__all__ = ['send_response']

from collections.abc import AsyncIterator

from funpaybotengine.types import Message
from conclave.platform.expressions.manager import EvaluationResult

lazy from conclave.app.components.funpay_component import FunPayComponent

from ..expressions.fragments import FunPayImageFragment


async def send_response(
    message: Message,
    response: EvaluationResult,
    funpay_component: FunPayComponent,
) -> AsyncIterator[Message]:
    """Replies to ``message`` with each part of ``response`` and yields the sent messages.

    FunPay cannot send text and an image in one message, so each part is a separate message.
    """
    for part in response.parts:
        if isinstance(part, FunPayImageFragment):
            sent = await message.reply(image=part.image_id)
        elif isinstance(part, str) and part.strip():  # FunPay does not accept blank messages
            sent = await message.reply(part)
        else:
            continue

        await funpay_component.mark_message_as_automatic(sent.id)
        yield sent
