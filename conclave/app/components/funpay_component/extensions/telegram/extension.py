from __future__ import annotations


__all__ = ['make_telegram_extension']

from typing import TYPE_CHECKING
from functools import partial

from conclave.platform.telegram.commands import Command

from conclave.app.components.telegram_component import (
    TelegramComponent,
    TelegramComponentExtension,
)
from conclave.app.components.funpay_component.properties.telegram_notifications import (
    FunPayNotificationsCategory,
)

from .ui.hints import router as hints_router
from .ui.review import (
    router as review_ui_router,
    registry as review_ui_registry,
)
from .properties import TelegramHintsProperties
from .ui.new_sale import registry as new_sale_ui_registry
from .ui.component import (
    router as component_ui_router,
    registry as component_ui_registry,
)
from .notifications import router as notifications_router
from .ui.new_message import (
    router as chat_reply_router,
    registry as new_message_ui_registry,
)
from .ui.auto_delivery import (
    router as auto_delivery_router,
    registry as auto_delivery_ui_registry,
)
from .ui.auto_response import (
    router as commands_router,
    registry as commands_ui_registry,
)
from .ui.offers_raiser import (
    router as offers_raiser_router,
    registry as offers_raiser_ui_registry,
)
from .ui.offer_overrides import (
    router as offer_overrides_router,
    registry as offer_overrides_ui_registry,
)
from .ui.first_response_cache import (
    router as first_response_cache_router,
    registry as first_response_cache_ui_registry,
)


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
