from __future__ import annotations


__all__ = ['send_response']

from collections.abc import AsyncIterator

from funpaybotengine.types import Message

from conclave.platform.expressions.manager import EvaluationResult

lazy from conclave.app.components.funpay_component import FunPayComponent

from ..expressions.fragments import FunPayImageFragment


async def send_response(
    chat_name: str,
    response: EvaluationResult,
    funpay_component: FunPayComponent,
) -> AsyncIterator[Message]:
    """Sends each part of ``response`` to the chat and yields the sent messages.

    FunPay cannot send text and an image in one message, so each part is a separate message.
    """
    for part in response.parts:
        if isinstance(part, FunPayImageFragment):
            sent = await funpay_component.bot.send_message(chat_name, image=part.image_id)
        elif isinstance(part, str) and part.strip():  # FunPay does not accept blank messages
            sent = await funpay_component.bot.send_message(chat_name, text=part)
        else:
            continue

        await funpay_component.mark_message_as_automatic(sent.id)
        yield sent
