from __future__ import annotations


__all__ = ['router']

from contextlib import suppress

from pyconfigtree import Properties
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

from conclave.platform.i18n import I18nString
from conclave.platform.telegram import Router
from conclave.platform.telegram.ui import UIManager
from conclave.app.components.telegram_component.ui.properties import (
    NodeMenuContext,
    PropertiesMenuIDs,
)
from conclave.app.components.funpay_component.properties.offer_overrides import (
    OfferIdNode,
    OffersByName,
    OfferNameNode,
    OfferOverrides,
)

from .states import AddingOfferOverrideState
from .menu_ids import OfferOverridesMenuIDs
from .callbacks import AddOfferOverrideCallback, OpenAddOfferOverrideMenuCallback


router = Router(name='app:funpay_component:telegram_extension:offer_overrides')


@router.callback_query(OpenAddOfferOverrideMenuCallback.filter())
async def open_add_offer_override_menu(
    query: CallbackQuery,
    cbd: OpenAddOfferOverrideMenuCallback,
    state: FSMContext,
    telegram_ui_manager: UIManager,
) -> None:
    result = await telegram_ui_manager.open_menu(
        menu_id=OfferOverridesMenuIDs.add_offer_menu,
        context=NodeMenuContext(node_path=cbd.node_path),
        environment=query,
    )
    await AddingOfferOverrideState(
        node_path=cbd.node_path,
        session_id=result.session.id,
        from_session_id=cbd.session_id,
    ).set(state)

    with suppress(Exception):
        await query.answer()


@router.callback_query(AddOfferOverrideCallback.filter())
async def add_offer_override_from_button(
    query: CallbackQuery,
    cbd: AddOfferOverrideCallback,
    state: FSMContext,
    properties: Properties,
    telegram_ui_manager: UIManager,
) -> None:
    node: OfferIdNode | OfferNameNode
    if cbd.offer_id is not None:
        overrides = properties.get_typed_node(cbd.node_path, OfferOverrides)
        node = overrides.get_by_id(cbd.offer_id) or await overrides.add_by_id(cbd.offer_id)
    elif cbd.offer_name is not None:
        by_name = properties.get_typed_node(cbd.node_path, OffersByName)
        node = by_name.get_by_name(cbd.offer_name) or await by_name.add_by_name(cbd.offer_name)
    else:
        await query.answer(I18nString('❌ Лот не указан.'), show_alert=True)
        return

    await _open_offer_settings(query, node, state, telegram_ui_manager, cbd.session_id)


@router.message(AddingOfferOverrideState.filter(), lambda m: m.text and m.text.strip())
async def add_offer_override_from_message(
    message: Message,
    state: FSMContext,
    properties: Properties,
    telegram_ui_manager: UIManager,
) -> None:
    state_data = await AddingOfferOverrideState.get(state)
    offers_node = properties.get_typed_node(state_data.node_path, OffersByName)

    name = (message.text or '').strip()
    node = offers_node.get_by_name(name) or await offers_node.add_by_name(name)

    await _open_offer_settings(message, node, state, telegram_ui_manager, state_data.session_id)


async def _open_offer_settings(
    trigger: Message | CallbackQuery,
    node: OfferIdNode | OfferNameNode,
    state: FSMContext,
    telegram_ui_manager: UIManager,
    session_id: str,
) -> None:
    """Opens the settings of an offer and closes the menu it was added from.

    :param session_id: Session of the menu the offer was added from.
    """
    # The state may already belong to another menu: then it must not be cleared.
    history = None
    if await state.get_state() == AddingOfferOverrideState.identifier:
        state_data = await AddingOfferOverrideState.get(state)
        if state_data.session_id == session_id:
            await state.clear()
            with suppress(Exception):
                session = await telegram_ui_manager.session_storage.get(state_data.from_session_id)
                history = [*session.history, session.current]

    await telegram_ui_manager.open_menu(
        menu_id=PropertiesMenuIDs.properties_menu,
        context=NodeMenuContext(node_path=list(node.path)),
        environment=trigger,
        history=history,
    )
    await telegram_ui_manager.close_session(session_id, trigger=trigger)
