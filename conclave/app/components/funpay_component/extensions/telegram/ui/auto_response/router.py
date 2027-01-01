from __future__ import annotations

from typing import TYPE_CHECKING

from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

from conclave.platform.telegram import Router
from conclave.platform.telegram.ui import UIManager, MenuContext

from conclave.app.components.telegram_component.ui.properties import (
    NodeMenuContext,
    PropertiesMenuIDs,
)

from .states import AddingAutoResponseRuleState
from .menu_ids import AutoResponseMenuIDs
from .callbacks import AddCommandCallback


if TYPE_CHECKING:
    from conclave.app.components.funpay_component import FunPayProperties


r = router = Router(name='app-funpay_component-telegram_extension-auto_response')


@r.callback_query(AddCommandCallback.filter())
async def send_add_auto_response_rule_menu(
    query: CallbackQuery,
    telegram_ui_manager: UIManager,
    state: FSMContext,
    cbd: AddCommandCallback,
) -> None:
    result = await telegram_ui_manager.open_menu(
        menu_id=AutoResponseMenuIDs.add_rule_menu,
        context=MenuContext(),
        environment=query,
    )

    state_data = AddingAutoResponseRuleState(
        session_id=result.session.id,
        from_session_id=cbd.session_id,
    )
    await state_data.set(state)
    await query.answer()


@r.message(AddingAutoResponseRuleState.filter())
async def add_auto_response_rule(
    message: Message,
    telegram_ui_manager: UIManager,
    state: FSMContext,
    funpay_props: FunPayProperties,
) -> None:
    if not message.text:
        return

    commands = funpay_props.auto_response
    to_open = commands.get_command_node(message.text)
    if to_open is None:
        to_open = await commands.add_command_node(message.text)

    state_data = await AddingAutoResponseRuleState.clear(state)

    try:
        old_session = await telegram_ui_manager.session_storage.get(state_data.from_session_id)
    except Exception:
        old_session = None

    await telegram_ui_manager.open_menu(
        menu_id=PropertiesMenuIDs.properties_menu,
        context=NodeMenuContext(node_path=to_open.path),
        environment=message,
        history=None if old_session is None else [*old_session.history, old_session.current],
    )
    await telegram_ui_manager.close_session(session_id=state_data.session_id)
