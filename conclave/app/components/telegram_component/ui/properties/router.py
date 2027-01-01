from __future__ import annotations

from aiogram import F
from pyconfigtree import Properties, BoolParameter, ListParameter
from aiogram.types import (
    Message,
    CallbackQuery as Query,
)
from aiogram.fsm.context import FSMContext
from pyconfigtree.exceptions import PyConfigTreeError

from conclave.platform.i18n import Translator, i
from conclave.platform.telegram import Router
from conclave.platform.telegram.ui import UIManager
from conclave.platform.logging.loggers import telegram as telegram_logger

from . import (
    states,
    builders,
    callbacks as cbs,
)
from .menu_ids import PropertiesMenuIDs


props_router = Router(name='app-telegram_component-ui-properties')
logger = telegram_logger.ui


@props_router.callback_query(cbs.NextValueCallback.filter())
async def next_value(
    q: Query,
    cbd: cbs.NextValueCallback,
    properties: Properties,
    ui_manager: UIManager,
) -> None:
    param = properties.get_parameter(cbd.node_path)
    if not isinstance(param, BoolParameter):
        raise ValueError('Not a bool param.')
    await param.set_value(not param.value, save=True)
    await ui_manager.rerender_session(session_id=cbd.session_id, trigger=q)
    await q.answer()


@props_router.callback_query(cbs.RemoveNodeCallback.filter())
async def remove_node(
    q: Query,
    cbd: cbs.RemoveNodeCallback,
    properties: Properties,
    ui_manager: UIManager,
) -> None:
    node = properties.get_node(cbd.node_path)
    if not node.parent:
        await q.answer('Невозможно удалить корневую ветку параметров.', show_alert=True)
        return

    parent = node.parent
    try:
        await parent.detach_node_with_hooks(node)
        if parent.source or parent.inherited_source:
            await parent.save()
    except Exception:
        logger.error(
            'An error occurred while deleting the node %s.',
            node=node.path,
            exc_info=True,
        )
        await q.answer(
            f'Произошла ошибка при удалении ветки параметров "{node.name}". Подробности в логах.',
            show_alert=True,
        )

    await q.answer(f'✅ Ветка параметров {node.name!r} удалена.')

    session = await ui_manager.session_storage.get(cbd.session_id)
    if not session.history:
        await ui_manager.close_session(session.id)
        return

    async with ui_manager.edit_session(cbd.session_id, trigger=q, rerender=True) as s:
        s.current = s.history[-1]
        s.history = s.history[:-1]


@props_router.callback_query(cbs.ManualValueInputCallback.filter())
async def change_value_state(
    q: Query,
    properties: Properties,
    ui_manager: UIManager,
    cbd: cbs.ManualValueInputCallback,
    state: FSMContext,
) -> None:
    node = properties.get_parameter(cbd.node_path)
    ctx = builders.ManualValueInputContext(node_path=cbd.node_path, open_session_id=cbd.session_id)
    await ui_manager.open_menu(PropertiesMenuIDs.value_manual_input_menu, ctx, q)

    await states.ChangingParameterValueState(
        node=node,  # type: ignore[arg-type]
        open_session=cbd.session_id,
    ).set(state)
    await q.answer()


@props_router.message(states.ChangingParameterValueState.filter())
async def change_value(
    m: Message,
    state: FSMContext,
    translator: Translator,
    ui_manager: UIManager,
) -> None:
    data = await states.ChangingParameterValueState.get(state)
    value = m.text if m.text != '-' else ''
    try:
        await data.node.set_value(value)
        await state.clear()
    except PyConfigTreeError:
        await m.answer(translator.translate(i('❌ Не удалось изменить значение параметра.')))
        return

    await ui_manager.clone_session(session_id=data.open_session, environment=m)
    await ui_manager.close_session(session_id=data.open_session, trigger=m)


@props_router.callback_query(cbs.ListActionCallback.filter(rule=F.action == 'remove'))
async def remove_selected_items(
    q: Query,
    properties: Properties,
    ui_manager: UIManager,
    cbd: cbs.ListActionCallback,
) -> None:
    node = properties.get_parameter(cbd.node_path)
    if not isinstance(node, ListParameter):
        raise ValueError(f'{node.path} is not a ListParameter.')

    async with ui_manager.edit_session(
        session_id=cbd.session_id,
        trigger=q,
        expected_revision=cbd.revision,
        rerender=True,
    ) as s:
        await node.pop_items(*cbd.selected)
        s.current.context_fields['selected_indexes'] = []


@props_router.callback_query(
    cbs.ListActionCallback.filter(rule=F.action.in_(['move_up', 'move_down'])),
)
async def move_selected_items(
    q: Query,
    properties: Properties,
    ui_manager: UIManager,
    cbd: cbs.ListActionCallback,
) -> None:
    node = properties.get_parameter(cbd.node_path)
    if not isinstance(node, ListParameter):
        raise ValueError(f'{node.path} is not a ListParameter.')
    selected = sorted(cbd.selected)

    async with ui_manager.edit_session(
        session_id=cbd.session_id,
        trigger=q,
        expected_revision=cbd.revision,
        rerender=True,
    ) as s:
        value = node.value
        if cbd.action == 'move_up' and selected[0] <= 0:
            await q.answer()
            return
        if cbd.action == 'move_down' and selected[-1] >= len(node.value):
            await q.answer()
            return

        for index in selected if cbd.action == 'move_up' else reversed(selected):
            to = index - 1 if cbd.action == 'move_up' else index + 1
            value[index], value[to] = value[to], value[index]
        await node.set_value(value)
        new_selected = [i + (-1 if cbd.action == 'move_up' else +1) for i in selected]
        s.current.context_fields['selected_indexes'] = new_selected  # type: ignore[assignment]


@props_router.callback_query(cbs.InsertItemsInListCallback.filter())
async def inserting_value_state(
    q: Query,
    properties: Properties,
    ui_manager: UIManager,
    cbd: cbs.InsertItemsInListCallback,
    state: FSMContext,
) -> None:
    node = properties.get_parameter(cbd.node_path)
    ctx = builders.ManualValueInputContext(
        node_path=cbd.node_path,
        open_session_id=cbd.session_id,
    )

    await ui_manager.open_menu(
        menu_id=PropertiesMenuIDs.list_new_items_input_menu,
        context=ctx,
        environment=q,
    )

    await states.InsertingListItemsState(
        node=node,  # type: ignore[arg-type]
        index=cbd.index,
        before=cbd.before,
        open_session=cbd.session_id,
    ).set(state)
    await q.answer()


@props_router.message(states.InsertingListItemsState.filter())
async def insert_list_items(
    m: Message,
    state: FSMContext,
    translator: Translator,
    ui_manager: UIManager,
) -> None:
    if not m.text:
        return
    data = await states.InsertingListItemsState.get(state)
    values = [i.replace('\\n', '\n') if i != '-' else '' for i in m.text.splitlines()]
    try:
        if data.index is None:
            await data.node.add_items(*values)
        else:
            new_value = data.node.value
            index = data.index if data.before else data.index + 1
            new_value[index:index] = values
            await data.node.set_value(new_value)
        await state.clear()
    except PyConfigTreeError:
        await m.answer(translator.translate(i('❌ Не удалось изменить значение параметра.')))
        return

    if data.before and data.index is not None:
        async with ui_manager.edit_session(session_id=data.open_session) as s:
            s.current.context_fields['selected_indexes'] = [data.index + len(values)]

    await ui_manager.clone_session(session_id=data.open_session, environment=m)
    await ui_manager.close_session(session_id=data.open_session, trigger=m)
