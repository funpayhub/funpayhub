from __future__ import annotations

from pathlib import Path

from aiogram.types import (
    Message,
    CallbackQuery as Query,
)
from aiogram.fsm.context import FSMContext as FSM

from conclave.platform.i18n import i
from conclave.platform.telegram import Router
from conclave.platform.telegram.ui import UIManager
from conclave.platform.goods_source import FileGoodsSource, GoodsSourcesManager

from conclave.app.components.funpay_component.properties import FunPayProperties
from conclave.app.components.telegram_component.ui.properties import NodeMenuContext

from . import (
    states,
    callbacks as cbs,
)
from .menu_ids import AutoDeliveryMenuIDs


r = router = Router(name='app-funpay_component-telegram_extension-auto_delivery')


@router.callback_query(cbs.DeleteAutoDeliveryRuleCallback.filter())
async def delete_rule(
    q: Query,
    funpay_props: FunPayProperties,
    cbd: cbs.DeleteAutoDeliveryRuleCallback,
    telegram_ui_manager: UIManager,
) -> None:
    if cbd.rule not in funpay_props.auto_delivery.persistent_subnodes:
        await q.answer(i('❌ Правило не найдено'), show_alert=True)
        return

    await funpay_props.auto_delivery.detach_node_with_hooks(cbd.rule)
    await funpay_props.auto_delivery.save()

    async with telegram_ui_manager.edit_session(
        session_id=cbd.session_id,
        rerender=True,
        trigger=q,
    ) as s:
        if s.history:
            s.current = s.history.pop()


@router.callback_query(cbs.OpenBindGoodsMenuCallback.filter())
async def open_bind_goods_menu(
    q: Query,
    cbd: cbs.OpenBindGoodsMenuCallback,
    state: FSM,
    telegram_ui_manager: UIManager,
    funpay_props: FunPayProperties,
) -> None:
    result = await telegram_ui_manager.open_menu(
        menu_id=AutoDeliveryMenuIDs.bind_source_list_menu,
        context=NodeMenuContext(
            node_path=funpay_props.auto_delivery.get_properties([cbd.rule]).path,
        ),
        environment=q,
    )

    await states.BindingGoodsSourceState(
        rule=cbd.rule,
        delete_session=result.session.id,
        open_session=cbd.session_id,
    ).set(state)


@router.callback_query(cbs.BindGoodsSourceToAutoDeliveryCallback.filter())
async def bind_goods_source(
    q: Query,
    cbd: cbs.BindGoodsSourceToAutoDeliveryCallback,
    funpay_props: FunPayProperties,
    state: FSM,
    goods_manager: GoodsSourcesManager,
    telegram_ui_manager: UIManager,
) -> None:
    source = goods_manager.get(cbd.source_id)
    if source is None:
        await q.answer(i('❌ Источник товаров не найден.'), show_alert=True)
        return

    state_obj = await states.BindingGoodsSourceState.clear(state)

    await (
        funpay_props.auto_delivery.get_properties([cbd.rule])
        .get_parameter(['goods_source'])
        .set_value(cbd.source_id)
    )

    if state_obj.open_session:
        await telegram_ui_manager.clone_session(state_obj.open_session, environment=q)
    if state_obj.delete_session is not None:
        await telegram_ui_manager.close_session(state_obj.delete_session, trigger=q)


@router.message(states.BindingGoodsSourceState.filter(), lambda msg: msg.text)
async def bind_goods_source_from_msg(
    m: Message,
    state: FSM,
    goods_manager: GoodsSourcesManager,
    funpay_props: FunPayProperties,
    telegram_ui_manager: UIManager,
) -> None:
    if not m.text:
        return

    path = Path('storage/goods') / m.text

    source = FileGoodsSource(source=path)
    if source.source_id in goods_manager:
        source = goods_manager[source.source_id]
    else:
        await goods_manager.add_source(FileGoodsSource, m.text)

    state_obj = await states.BindingGoodsSourceState.clear(state)
    await (
        funpay_props.auto_delivery.get_properties([state_obj.rule])
        .get_parameter(['goods_source'])
        .set_value(source.source_id)
    )

    if state_obj.open_session:
        await telegram_ui_manager.clone_session(state_obj.open_session, environment=m)
    if state_obj.delete_session:
        await telegram_ui_manager.close_session(state_obj.delete_session, trigger=m)
