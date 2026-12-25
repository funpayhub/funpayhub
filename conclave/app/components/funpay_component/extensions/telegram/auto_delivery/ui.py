from __future__ import annotations

from conclave.platform.i18n import I18nString
from conclave.platform.telegram.ui import (
    MenuSpec,
    UIRegistry,
    MenuBuildContext,
    MenuBuildingSpec,
    KeyboardBlockSpec,
    MenuBuildingState,
)
from conclave.platform.goods_source import GoodsSourcesManager
from conclave.platform.app.components.telegram.menu_ids import MenuIDs
from conclave.platform.app.components.telegram.ui.widgets import cancel_button
from conclave.platform.app.components.telegram.ui.finalizers import StripAndNavigationFinalizer
from conclave.platform.app.components.telegram.properties.builders import NodeMenuContext

from conclave.app.components.funpay_component.properties import FunPayProperties

from ..menu_ids import MenuIDs as ExtensionMenuIDs
from .callbacks import (
    OpenBindGoodsMenu,
    BindGoodsSourceToAutoDelivery,
)


registry = UIRegistry()


@registry.add_menu_builder(
    menu_id=ExtensionMenuIDs.auto_delivery.bind_source_list_menu,
    context_type=NodeMenuContext,
)
async def bind_source_list_menu(
    ctx: MenuBuildContext[NodeMenuContext],
    goods_manager: GoodsSourcesManager,
):
    menu = MenuSpec()
    menu.body_text = I18nString(
        '🗳 Выберите источник товаров из списка или введтите название вручную.',
    )

    for source in goods_manager.values():
        menu.main_keyboard.append(
            KeyboardBlockSpec.callback_button(
                block_id=f'bind_goods_source:{source.source_id}',
                text=f'[{await source.len()}] {source.source_id}',
                callback_data=BindGoodsSourceToAutoDelivery(
                    rule=ctx.context.node_path[-1],
                    source_id=source.source_id,
                ),
            ),
        )

    menu.footer_keyboard.append(
        KeyboardBlockSpec.prerendered_block(block_id='cancel', block=cancel_button()),
    )

    return MenuBuildingSpec(menu=menu, finalizer=StripAndNavigationFinalizer())


async def is_ad_node_filter(
    ctx: MenuBuildContext[NodeMenuContext],
    state: MenuBuildingState,
    funpay_props: FunPayProperties,
) -> bool:
    ad_props_path = funpay_props.auto_delivery.path
    if len(ctx.context.node_path) != (len(ad_props_path) + 1):
        return False

    if tuple(ctx.context.node_path[: len(ad_props_path)]) != ad_props_path:
        return False
    return True


@registry.add_menu_modification(
    menu_id=MenuIDs.properties.properties_menu,
    modification_id='app:replace_sources_list_button',
    filter=is_ad_node_filter,
)
async def replace_sources_list_button_modification(
    ctx: MenuBuildContext[NodeMenuContext],
    state: MenuBuildingState,
) -> MenuBuildingState:
    entry_path = [*ctx.context.node_path, 'goods_source']
    for index, block in enumerate(state.menu.main_keyboard):
        if block.block_id != f'hubplatform.properties.{":".join(entry_path)}':
            continue

        btn = KeyboardBlockSpec.callback_button(
            block_id='bind_goods_source',
            text=I18nString('🗳 Источник товаров'),
            callback_data=OpenBindGoodsMenu(rule=ctx.context.node_path[-1]).pack(),
        )
        state.menu.main_keyboard[index] = btn
        break
    return state
