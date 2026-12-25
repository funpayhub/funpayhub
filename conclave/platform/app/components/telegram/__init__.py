from __future__ import annotations


__all__ = [
    'TELEGRAM_APP_ROUTER',
    'TELEGRAM_APP_UI_REGISTRY',
    'TelegramComponent',
    'TelegramComponentExtension',
]


from conclave.platform.telegram.ui import UIRegistry
from conclave.platform.telegram.dispatching import Router

from .component import TelegramComponent, TelegramComponentExtension
from .ui.router import ui_router
from .ui.builders import basic_ui_registry
from .plugins.router import plugins_router
from .plugins.builders import plugins_ui_registry
from .properties.router import props_router
from .properties.builders import properties_ui_registry
from .expressions.builders import expressions_ui_registry
from .goods_sources.router import goods_sources_router
from .goods_sources.builders import goods_sources_ui_registry


TELEGRAM_APP_ROUTER = Router(name='hubplatform.telegram_app')
TELEGRAM_APP_ROUTER.include_routers(
    props_router,
    goods_sources_router,
    plugins_router,
    ui_router,
)

TELEGRAM_APP_UI_REGISTRY = UIRegistry()
TELEGRAM_APP_UI_REGISTRY.merge_from(
    properties_ui_registry,
    expressions_ui_registry,
    goods_sources_ui_registry,
    plugins_ui_registry,
    basic_ui_registry,
)
