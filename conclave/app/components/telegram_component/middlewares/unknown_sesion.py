from __future__ import annotations


__all__ = ['UnknownSessionMiddleware']

from typing import TYPE_CHECKING, Any
from contextlib import suppress
from collections.abc import Callable, Awaitable

from aiogram import BaseMiddleware
from aiogram.types import (
    CallbackQuery,
    TelegramObject,
)

from conclave.platform.telegram.ui.session.storage.exceptions import MenuSessionNotFoundError


if TYPE_CHECKING:
    pass


class UnknownSessionMiddleware(BaseMiddleware):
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
        except MenuSessionNotFoundError:
            with suppress(Exception):
                await event.answer(
                    '🤔 Не удалось распознать меню. Возможно, его данные были очищены. '
                    'Пожалуйста, открой его ещё раз.',
                    show_alert=True,
                )
