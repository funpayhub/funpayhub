from __future__ import annotations


__all__ = ['make_telegram_extension']

from typing import TYPE_CHECKING
from functools import partial

from conclave.platform.telegram.commands import Command
from conclave.platform.app.components.telegram.component import TelegramComponentExtension

from conclave.app.components.telegram_component import TelegramComponent
from conclave.app.components.funpay_component.properties.telegram_notifications import (
    FunPayNotificationsCategory,
)

from .chat_reply import router as chat_reply_router
from .properties import TelegramHintsProperties
from .hints.router import router as hints_router
from .review_ui.ui import registry as review_ui_registry
from .notifications import router as notifications_router
from .new_sale_ui.ui import registry as new_sale_ui_registry
from .component_ui.ui import registry as component_ui_registry
from .auto_delivery.ui import registry as auto_delivery_ui_registry
from .auto_response.ui import registry as commands_ui_registry
from .review_ui.router import router as review_ui_router
from .new_message_ui.ui import registry as new_message_ui_registry
from .component_ui.router import router as component_ui_router
from .offers_raiser_ui.ui import registry as offers_raiser_ui_registry
from .auto_delivery.router import router as auto_delivery_router
from .auto_response.router import router as commands_router
from .offer_overrides_ui.ui import registry as offer_overrides_ui_registry
from .offers_raiser_ui.router import router as offers_raiser_router
from .offer_overrides_ui.router import router as offer_overrides_router
from .first_response_cache_ui.ui import registry as first_response_cache_ui_registry
from .first_response_cache_ui.router import router as first_response_cache_router


if TYPE_CHECKING:
    from conclave.app.components.funpay_component import FunPayComponent


async def _setup_call(
    funpay_component: FunPayComponent,
    telegram_component: TelegramComponent,
) -> None:
    telegram_component.properties.notifications.attach_node(FunPayNotificationsCategory())
    await telegram_component.properties.notifications.load()
    funpay_component.bot_router.attach_router(notifications_router)
    telegram_component.properties.appearance.attach_node(TelegramHintsProperties())
    await telegram_component.properties.load(same_source_only=True)


def make_telegram_extension(funpay_component: FunPayComponent) -> TelegramComponentExtension:
    return TelegramComponentExtension(
        ui=[
            auto_delivery_ui_registry,
            new_message_ui_registry,
            new_sale_ui_registry,
            commands_ui_registry,
            review_ui_registry,
            first_response_cache_ui_registry,
            offers_raiser_ui_registry,
            component_ui_registry,
            offer_overrides_ui_registry,
        ],
        commands=[
            Command(
                command='funpay_component',
                description='FunPay компонент',
            ),
            Command(
                command='first_response_cache',
                description='Кэш приветствий',
            ),
            Command(
                command='auto_raise_ui',
                description='Автоподнятие лотов',
            ),
        ],
        routers=[
            auto_delivery_router,
            commands_router,
            review_ui_router,
            first_response_cache_router,
            offers_raiser_router,
            component_ui_router,
            offer_overrides_router,
            chat_reply_router,
            hints_router,
        ],
        setup_call=partial(_setup_call, funpay_component),
    )
