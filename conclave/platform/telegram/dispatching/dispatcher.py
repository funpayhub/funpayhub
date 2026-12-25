from __future__ import annotations


__all__ = ['Dispatcher']

import html
from typing import Any
from collections.abc import Callable

from aiogram import Dispatcher as AiogramDispatcher
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.strategy import FSMStrategy
from aiogram.fsm.storage.base import BaseStorage, BaseEventIsolation

from conclave.platform.telegram.callback_data import parse_callback_data
from conclave.platform.telegram.callback_data.exceptions import CallbackDataUnpackError
from conclave.platform.telegram.callback_data.hash.service import HashService, global_hash_service
from conclave.platform.telegram.callback_data.hash.exceptions import BadHashError

from .router import Router


async def unescape_callback_data(
    handler: Callable[..., Any],
    event: CallbackQuery,
    data: dict[str, Any],
) -> Any:
    if not event.data or not isinstance(event.message, Message):
        return await handler(event, data)

    msg = event.message

    if msg.reply_markup:
        for line in msg.reply_markup.inline_keyboard:
            for button in line:
                if button.callback_data == event.data:
                    return await handler(event, data)

    object.__setattr__(event, 'data', html.unescape(event.data))
    return await handler(event, data)


async def parse_callback_data_middleware(
    handler: Callable[..., Any],
    event: CallbackQuery,
    data: dict[str, Any],
) -> Any:
    hash_service: HashService | None = data.get('hash_service')
    if hash_service is None:
        return None  # todo: Error event?

    if event.data is None:
        return None

    if hash_service.is_hash(event.data):
        try:
            unhashed = hash_service.unhash(event.data).query
            object.__setattr__(event, 'data', unhashed)
        except BadHashError:
            return None  # todo: Error event?

    try:
        parse_callback_data(event)
    except CallbackDataUnpackError:
        return None  # todo: Error event?

    return await handler(event, data)


class Dispatcher(AiogramDispatcher, Router):
    def __init__(
        self,
        *,  # * - Preventing to pass instance of Bot to the FSM storage
        storage: BaseStorage | None = None,
        fsm_strategy: FSMStrategy = FSMStrategy.USER_IN_CHAT,
        events_isolation: BaseEventIsolation | None = None,
        disable_fsm: bool = False,
        name: str | None = None,
        hash_service: HashService | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(
            storage=storage,
            fsm_strategy=fsm_strategy,
            events_isolation=events_isolation,
            disable_fsm=disable_fsm,
            name=name,
            hash_service=hash_service if hash_service is not None else global_hash_service(),
            **kwargs,
        )

        self.callback_query.outer_middleware(unescape_callback_data)
        self.callback_query.outer_middleware(parse_callback_data_middleware)  # type: ignore[arg-type]
