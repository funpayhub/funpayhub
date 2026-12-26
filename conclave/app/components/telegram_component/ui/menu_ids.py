from __future__ import annotations


__all__ = ['MenuIDs']

from .general.menu_ids import BasicUIMenuIDs
from .plugins.menu_ids import PluginsMenuIDs
from .updates.menu_ids import UpdatesUIMenuIDs
from .main_menu.menu_ids import MainMenuUIMenuIDs
from .components.menu_ids import ComponentsUIMenuIDs
from .properties.menu_ids import PropertiesMenuIDs
from .expressions.menu_ids import ExpressionsMenuIDs
from .goods_sources.menu_ids import GoodsSourcesMenuIDs
from .notifications.menu_ids import NotificationsUIMenuIDs


class MenuIDs:
    """Groups the menu IDs of the UI packages.

    Use it only outside of ``ui``. Inside, it causes a circular import.
    """

    properties = PropertiesMenuIDs
    expressions = ExpressionsMenuIDs
    goods_sources = GoodsSourcesMenuIDs
    plugins = PluginsMenuIDs
    general = BasicUIMenuIDs
    main_menu = MainMenuUIMenuIDs
    components = ComponentsUIMenuIDs
    notifications = NotificationsUIMenuIDs
    updates = UpdatesUIMenuIDs
