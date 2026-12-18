from __future__ import annotations

from pathlib import Path
from contextlib import suppress

from aiogram.types import (
    Message,
    CallbackQuery as Query,
)
from hubplatform.i18n import I18nString
from aiogram.fsm.context import FSMContext as FSM
from hubplatform.telegram import Router
from hubplatform.telegram.ui import UIManager, MenuContext
from hubplatform.goods_source import FileGoodsSource, GoodsSourcesManager
from hubplatform.app.components.telegram.menu_ids import MenuIDs
from hubplatform.app.components.telegram.properties.builders import NodeMenuContext

from dothub.app.components.funpay_component.properties import FunPayProperties

from . import (
    states,
    callbacks as cbs,
)
from ..menu_ids import MenuIDs as ExtensionMenuIDs


r = router = Router(name='fph:auto_delivery')


@router.callback_query(cbs.OpenAddAutoDeliveryRuleMenu.filter())
async def open_add_auto_delivery_rule_menu(
    q: Query,
    state: FSM,
    telegram_ui_manager: UIManager,
    cbd: cbs.OpenAddAutoDeliveryRuleMenu,
) -> None:
    result = await telegram_ui_manager.open_menu(
        menu_id=ExtensionMenuIDs.auto_delivery.add_rule_menu,
        context=MenuContext(),
        environment=q,
    )
    await states.AddingAutoDeliveryRule(
        open_session=cbd.session_id,
        delete_session=result.session.id,
    ).set(state)

    with suppress(Exception):
        await q.answer()


@router.callback_query(cbs.AddAutoDeliveryRule.filter())
@router.message(states.AddingAutoDeliveryRule.filter(), lambda m: m.text)
async def add_rule(
    obj: Query | Message,
    state: FSM,
    funpay_props: FunPayProperties,
    telegram_ui_manager: UIManager,
    cbd: cbs.AddAutoDeliveryRule | None = None,
) -> None:
    rule = cbd.rule if cbd is not None else obj.text
    if rule in funpay_props.auto_delivery.persistent_subnodes:
        await obj.answer(I18nString('❌ Правило уже существует.'), show_alert=True)

    state_obj = await states.AddingAutoDeliveryRule.clear(state)
    entry = await funpay_props.auto_delivery.add_auto_delivery_rule(rule)
    await funpay_props.auto_delivery.save()

    if state_obj.open_session:
        session = await telegram_ui_manager.session_storage.get(state_obj.open_session)
        await telegram_ui_manager.open_menu(
            menu_id=MenuIDs.properties.properties_menu,
            context=NodeMenuContext(node_path=entry.path),
            environment=obj,
            history=session.history + [session.current],
        )
    if state_obj.delete_session:
        await telegram_ui_manager.close_session(state_obj.delete_session, trigger=obj)


@router.callback_query(cbs.DeleteAutoDeliveryRule.filter())
async def delete_rule(
    q: Query,
    funpay_props: FunPayProperties,
    cbd: cbs.DeleteAutoDeliveryRule,
    telegram_ui_manager: UIManager,
) -> None:
    if cbd.rule not in funpay_props.auto_delivery.persistent_subnodes:
        await q.answer(I18nString('❌ Правило не найдено'), show_alert=True)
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


@router.callback_query(cbs.OpenBindGoodsMenu.filter())
async def open_bind_goods_menu(
    q: Query,
    cbd: cbs.OpenBindGoodsMenu,
    state: FSM,
    telegram_ui_manager: UIManager,
    funpay_props: FunPayProperties,
) -> None:
    result = await telegram_ui_manager.open_menu(
        menu_id=ExtensionMenuIDs.auto_delivery.bind_source_list_menu,
        context=NodeMenuContext(
            node_path=funpay_props.auto_delivery.get_properties([cbd.rule]).path,
        ),
        environment=q,
    )

    await states.BindingGoodsSource(
        rule=cbd.rule,
        delete_session=result.session.id,
        open_session=cbd.session_id,
    ).set(state)


@router.callback_query(cbs.BindGoodsSourceToAutoDelivery.filter())
async def bind_goods_source(
    q: Query,
    cbd: cbs.BindGoodsSourceToAutoDelivery,
    funpay_props: FunPayProperties,
    state: FSM,
    goods_manager: GoodsSourcesManager,
    telegram_ui_manager: UIManager,
) -> None:
    source = goods_manager.get(cbd.source_id)
    if source is None:
        await q.answer(I18nString('❌ Источник товаров не найден.'), show_alert=True)
        return

    state_obj = await states.BindingGoodsSource.clear(state)

    await (
        funpay_props.auto_delivery.get_properties([cbd.rule])
        .get_parameter(['goods_source'])
        .set_value(cbd.source_id)
    )

    if state_obj.open_session:
        await telegram_ui_manager.clone_session(state_obj.open_session, environment=q)
    if state_obj.delete_session is not None:
        await telegram_ui_manager.close_session(state_obj.delete_session, trigger=q)


@router.message(states.BindingGoodsSource.filter(), lambda msg: msg.text)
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

    state_obj = await states.BindingGoodsSource.clear(state)
    await (
        funpay_props.auto_delivery.get_properties([state_obj.rule])
        .get_parameter(['goods_source'])
        .set_value(source.source_id)
    )

    if state_obj.open_session:
        await telegram_ui_manager.clone_session(state_obj.open_session, environment=m)
    if state_obj.delete_session:
        await telegram_ui_manager.close_session(state_obj.delete_session, trigger=m)
