from __future__ import annotations


__all__ = ['UnexpectedErrorMiddleware']

from typing import TYPE_CHECKING, Any
from contextlib import suppress
from collections.abc import Callable, Awaitable

from aiogram import BaseMiddleware
from aiogram.types import (
    CallbackQuery,
    TelegramObject,
)
from aiogram.exceptions import TelegramBadRequest

from conclave.loggers import telegram_component as logger


if TYPE_CHECKING:
    pass


class UnexpectedErrorMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if not isinstance(event, CallbackQuery):
            return await handler(event, data)

        try:
            return await handler(event, data)
        except Exception as e:
            if isinstance(e, TelegramBadRequest) and 'message is not modified' in str(e):
                with suppress(Exception):
                    await event.answer()
                return None

            with suppress(Exception):
                await event.answer(
                    '🤬 Кто-то нажал на кнопку и все сломал.\n'
                    '💀 Ладно, ладно, всё было сломано еще до тебя.\n'
                    'Сообщи об этой ошибке разработчику, пожалуйста.',
                    show_alert=True,
                )
            logger.error(
                'An error occurred while executing callback %s.',
                event.data,
                exc_info=True,
            )
