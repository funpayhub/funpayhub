from __future__ import annotations

from typing import TYPE_CHECKING

from conclave.platform.i18n import i
from conclave.platform.telegram.ui import (
    MenuSpec,
    UIRegistry,
    MenuContext,
    MenuBuildContext,
    MenuBuildingSpec,
    KeyboardBlockSpec,
    MenuBuildingState,
)

from conclave.app.components.telegram_component.ui.properties import (
    NodeMenuContext,
    PropertiesMenuIDs,
)
from conclave.app.components.telegram_component.ui.general.widgets import cancel_button
from conclave.app.components.telegram_component.ui.general.finalizers import (
    StripAndNavigationFinalizer,
)

from .menu_ids import AutoResponseMenuIDs
from .callbacks import AddCommandCallback


if TYPE_CHECKING:
    from conclave.app.components.funpay_component import FunPayProperties

registry = UIRegistry()


@registry.add_menu_builder(
    menu_id=AutoResponseMenuIDs.add_rule_menu,
    context_type=MenuContext,
)
async def add_command_menu(
    ctx: MenuBuildContext[MenuContext],
) -> None:
    menu = MenuSpec()
    menu.body_text = (
        '<h1>⚡️ Новая команда автоответа</h1><b>✍️ Отправьте команду, которую хотите добавить.</b>'
    )

    menu.footer_keyboard.append(
        KeyboardBlockSpec.prerendered_block(
            block_id='app-funpay_component-telegram_extension-auto_response-cancel',
            block=cancel_button(),
        ),
    )
    return MenuBuildingSpec(menu=menu, finalizer=StripAndNavigationFinalizer())


@registry.add_menu_modification(
    menu_id=PropertiesMenuIDs.properties_menu,
    modification_id='app-funpay_component-telegram_extension-auto_response-add_command_button',
)
class AddCommandButtonModification:
    async def filter(
        self,
        ctx: MenuBuildContext[NodeMenuContext],
        menu: MenuBuildingState,
        funpay_props: FunPayProperties,
    ) -> bool:
        return tuple(ctx.context.node_path) == funpay_props.auto_response.path

    async def __call__(
        self,
        ctx: MenuBuildContext[NodeMenuContext],
        state: MenuBuildingState,
    ) -> MenuBuildingState:
        state.menu.footer_keyboard.append(
            KeyboardBlockSpec.callback_button(
                block_id='app-funpay_component-telegram_extension-auto_response-add_command',
                text=i('➕ Добавить команду'),
                callback_data=AddCommandCallback(),
            ),
        )
        return state
