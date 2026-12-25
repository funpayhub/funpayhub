from __future__ import annotations

from conclave.platform.telegram.ui import (
    MenuSpec,
    UIRegistry,
    MenuContext,
    MenuBuildContext,
    MenuBuildingSpec,
)
from conclave.platform.app.components.telegram.ui.finalizers import StripAndNavigationFinalizer

from .menu_ids import ComponentsUIMenuIDs


registry = UIRegistry()


@registry.add_menu_builder(menu_id=ComponentsUIMenuIDs.components_menu)
async def build_components_menu(ctx: MenuBuildContext[MenuContext]) -> MenuBuildingSpec:
    """
    List of app components.

    Empty by default: each component adds its own button with a menu modification
    (``UIRegistry.add_menu_modification(ComponentsUIMenuIDs.components_menu, ...)``).
    """
    menu = MenuSpec()
    menu.header_text = '<h2>🔌 Интеграции</h2>'
    menu.body_text = (
        '<p>Интеграции подключают <b>Conclave</b> к торговым площадкам, '
        'социальным сетям и другим сервисам.</p>'
        '<p><i>Выберите интеграцию, чтобы посмотреть её состояние и настроить.</i></p>'
    )
    return MenuBuildingSpec(menu=menu, finalizer=StripAndNavigationFinalizer())
