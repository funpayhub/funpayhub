from __future__ import annotations

from conclave.platform.i18n import i
from conclave.platform.telegram.ui import (
    MenuSpec,
    UIRegistry,
    MenuContext,
    MenuBuildContext,
    MenuBuildingSpec,
    KeyboardBlockSpec,
)

from .widgets import cancel_button
from .menu_ids import BasicUIMenuIDs
from .finalizers import StripAndNavigationFinalizer


basic_ui_registry = UIRegistry()


@basic_ui_registry.add_menu_builder(
    menu_id=BasicUIMenuIDs.manual_change_page_menu,
    context_type=MenuContext,
)
async def build_value_manual_input_menu(ctx: MenuBuildContext[MenuContext]) -> MenuBuildingSpec:
    menu_spec = MenuSpec()
    menu_spec.body_text = i('app-telegram_component-ui-basic-enter_new_page_number')
    menu_spec.footer_keyboard.append(
        KeyboardBlockSpec.prerendered_block(
            block_id='app-telegram_component-ui-clear_state',
            block=cancel_button(),
        ),
    )

    return MenuBuildingSpec(menu=menu_spec, finalizer=StripAndNavigationFinalizer())
