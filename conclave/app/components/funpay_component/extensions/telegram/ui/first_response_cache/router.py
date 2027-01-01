from __future__ import annotations

import re
from typing import TYPE_CHECKING

from aiogram import F
from aiogram.types import (
    Message,
    CallbackQuery as Query,
)
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext

from conclave.platform.telegram import Router
from conclave.platform.telegram.ui import UIManager, MenuContext
from conclave.platform.telegram.ui.session import MenuFrame

from conclave.app.components.telegram_component.ui.utils import abort_input, finish_input

from . import (
    states,
    callbacks as cbs,
)
from .ui import TIME_FORMAT_HINT, ChatInputMenuContext, parse_ts
from .menu_ids import FirstResponseCacheMenuIDs


if TYPE_CHECKING:
    from conclave.app.components.funpay_component.greetings_cache import GreetingsCache


router = Router(name='app-funpay_component-telegram_extension-first_response_cache')

CHAT_NAME_RE = re.compile(r'users-\d+-\d+', re.ASCII)


@router.message(Command('first_response_cache'))
async def open_first_response_cache_menu(m: Message, telegram_ui_manager: UIManager) -> None:
    await telegram_ui_manager.open_menu(
        menu_id=FirstResponseCacheMenuIDs.chats_list,
        context=MenuContext(),
        environment=m,
    )


@router.callback_query(cbs.SetChatTimestampToNowCallback.filter())
async def set_chat_timestamp_to_now(
    q: Query,
    cbd: cbs.SetChatTimestampToNowCallback,
    first_response_cache: GreetingsCache,
    telegram_ui_manager: UIManager,
) -> None:
    await first_response_cache.update(cbd.chat_name)
    async with telegram_ui_manager.edit_session(
        session_id=cbd.session_id,
        rerender=True,
        trigger=q,
    ):
        pass
    await q.answer('🕒 Время обновлено.')


@router.callback_query(cbs.RemoveChatFromCacheCallback.filter())
async def remove_chat_from_cache(
    q: Query,
    cbd: cbs.RemoveChatFromCacheCallback,
    first_response_cache: GreetingsCache,
    telegram_ui_manager: UIManager,
) -> None:
    await first_response_cache.remove(cbd.chat_name)
    async with telegram_ui_manager.edit_session(
        session_id=cbd.session_id,
        rerender=True,
        trigger=q,
    ) as s:
        if s.history:
            s.current = s.history.pop()
        else:
            s.current = MenuFrame.from_menu_context(
                menu_id=FirstResponseCacheMenuIDs.chats_list,
                menu_context=MenuContext(),
            )
    await q.answer('🗑 Чат удалён из кэша.')


@router.callback_query(cbs.StartChatInputCallback.filter())
async def start_chat_input(
    q: Query,
    cbd: cbs.StartChatInputCallback,
    state: FSMContext,
    telegram_ui_manager: UIManager,
) -> None:
    result = await telegram_ui_manager.open_menu(
        menu_id=FirstResponseCacheMenuIDs.chat_input,
        context=ChatInputMenuContext(
            action=cbd.action,
            chat_name=cbd.chat_name,
            return_session_id=cbd.session_id,
        ),
        environment=q,
    )
    await states.EnteringChatDataState(
        action=cbd.action,
        chat_name=cbd.chat_name,
        return_session_id=cbd.session_id,
        input_session_id=result.session.id,
    ).set(state)
    await q.answer()


@router.message(states.EnteringChatDataState.filter(F.action == 'add'))
async def add_chat(
    m: Message,
    state: FSMContext,
    first_response_cache: GreetingsCache,
    telegram_ui_manager: UIManager,
) -> None:
    data = await states.EnteringChatDataState.get(state)
    chat_name = (m.text or '').strip()
    if not CHAT_NAME_RE.fullmatch(chat_name):
        await m.answer('❌ Имя чата должно быть в формате users-123-456.')
        return

    await first_response_cache.update(chat_name)
    await finish_input(
        m,
        state,
        telegram_ui_manager,
        data.return_session_id,
        data.input_session_id,
    )


@router.message(states.EnteringChatDataState.filter(F.action == 'set_time'))
async def set_chat_time(
    m: Message,
    state: FSMContext,
    first_response_cache: GreetingsCache,
    telegram_ui_manager: UIManager,
) -> None:
    data = await states.EnteringChatDataState.get(state)
    if data.chat_name is None:
        await abort_input(m, state, telegram_ui_manager, data.input_session_id)
        return

    try:
        ts = parse_ts(m.text or '')
    except ValueError:
        await m.answer(f'❌ Неверный формат. Ожидается {TIME_FORMAT_HINT}.')
        return

    await first_response_cache.update(data.chat_name, ts=ts)
    await finish_input(
        m,
        state,
        telegram_ui_manager,
        data.return_session_id,
        data.input_session_id,
    )
