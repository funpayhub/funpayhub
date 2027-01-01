from __future__ import annotations

from conclave.platform.i18n import i
from conclave.platform.telegram.ui import (
    MenuSpec,
    UIRegistry,
    MenuBuildContext,
    MenuBuildingSpec,
    KeyboardBlockSpec,
    MenuBuildingState,
)
from conclave.platform.goods_source import GoodsSourcesManager

from conclave.app.components.funpay_component.properties import FunPayProperties
from conclave.app.components.telegram_component.ui.properties import (
    NodeMenuContext,
    PropertiesMenuIDs,
)
from conclave.app.components.telegram_component.ui.general.widgets import cancel_button
from conclave.app.components.telegram_component.ui.general.finalizers import (
    StripAndNavigationFinalizer,
)

from .menu_ids import AutoDeliveryMenuIDs
from .callbacks import (
    OpenBindGoodsMenuCallback,
    BindGoodsSourceToAutoDeliveryCallback,
)


registry = UIRegistry()


@registry.add_menu_builder(
    menu_id=AutoDeliveryMenuIDs.bind_source_list_menu,
    context_type=NodeMenuContext,
)
async def bind_source_list_menu(
    ctx: MenuBuildContext[NodeMenuContext],
    goods_manager: GoodsSourcesManager,
):
    menu = MenuSpec()
    menu.body_text = i('🗳 Выберите источник товаров из списка или введтите название вручную.')

    for source in goods_manager.values():
        menu.main_keyboard.append(
            KeyboardBlockSpec.callback_button(
                block_id=f'app-funpay_component-telegram_extension-auto_delivery-bind_goods_source-{source.source_id}',
                text=f'[{await source.len()}] {source.source_id}',
                callback_data=BindGoodsSourceToAutoDeliveryCallback(
                    rule=ctx.context.node_path[-1],
                    source_id=source.source_id,
                ),
            ),
        )

    menu.footer_keyboard.append(
        KeyboardBlockSpec.prerendered_block(
            block_id='app-funpay_component-telegram_extension-auto_delivery-cancel',
            block=cancel_button(),
        ),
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
    menu_id=PropertiesMenuIDs.properties_menu,
    modification_id='app-funpay_component-telegram_extension-auto_delivery-replace_sources_list_button',
    filter=is_ad_node_filter,
)
async def replace_sources_list_button_modification(
    ctx: MenuBuildContext[NodeMenuContext],
    state: MenuBuildingState,
) -> MenuBuildingState:
    entry_path = [*ctx.context.node_path, 'goods_source']
    for index, block in enumerate(state.menu.main_keyboard):
        if block.block_id != f'app-telegram_component-ui-properties-{"-".join(entry_path)}':
            continue

        btn = KeyboardBlockSpec.callback_button(
            block_id='app-funpay_component-telegram_extension-auto_delivery-bind_goods_source',
            text=i('🗳 Источник товаров'),
            callback_data=OpenBindGoodsMenuCallback(rule=ctx.context.node_path[-1]).pack(),
        )
        state.menu.main_keyboard[index] = btn
        break
    return state
