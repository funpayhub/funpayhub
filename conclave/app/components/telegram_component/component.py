from __future__ import annotations


__all__ = ['TelegramComponent']

import os
import asyncio
from collections.abc import Sequence

from aiogram.types import Message, InputRichMessage, InlineKeyboardMarkup
from conclave.platform.app import HubPlatformApp
from conclave.platform.telegram.ui import MenuContext, MenuEnvironment, MenuDeliveryResult
from conclave.platform.app.components.telegram import TelegramComponent as BaseTelegramComponent

from .properties import TelegramProperties
from .middlewares import AccessControlMiddleware
from .components.other import router as bot_description_router
from .components.commands import router as commands_router
from .components.updates_ui import (
    router as updates_router,
    registry as updates_registry,
)
from .components.main_menu_ui import (
    router as main_menu_ui_router,
    registry as main_menu_ui_registry,
)
from .components.components_ui import registry as components_ui_registry
from .middlewares.unknown_sesion import UnknownSessionMiddleware
from .components.notifications_ui import (
    router as notifications_ui_router,
    registry as notifications_ui_registry,
)
from .middlewares.unexpected_error import UnexpectedErrorMiddleware


class TelegramComponent(BaseTelegramComponent):
    def __init__(self, properties: TelegramProperties):
        telegram_token = os.environ.get('TELEGRAM_TOKEN', properties.bot.token.value)
        super().__init__(
            token=telegram_token,
            proxy=properties.bot.proxy.value or None,
        )
        self._properties = properties

        access_control_mdw = AccessControlMiddleware(properties)
        self.dispatcher.message.outer_middleware._middlewares.insert(0, access_control_mdw)
        self.dispatcher.callback_query.outer_middleware._middlewares.insert(0, access_control_mdw)
        self.dispatcher.callback_query.outer_middleware(UnexpectedErrorMiddleware())
        self.dispatcher.callback_query.outer_middleware(UnknownSessionMiddleware())

        self.dispatcher.include_routers(
            commands_router,
            bot_description_router,
            main_menu_ui_router,
            notifications_ui_router,
            updates_router,
        )
        self.ui_registry.merge_from(
            notifications_ui_registry,
            main_menu_ui_registry,
            components_ui_registry,
            updates_registry,
        )

    @property
    def properties(self) -> TelegramProperties:
        return self._properties

    async def setup(self, app: HubPlatformApp) -> None:
        app.properties.attach_node(self._properties)
        app.app_context.provide(self.component_name, 'telegram_properties', self._properties)
        app.app_context.provide(self.component_name, 'telegram_component', self)
        await super().setup(app)

    def send_menu_notification(
        self,
        notifications_channel_path: Sequence[str],
        menu_id: str,
        menu_context: MenuContext,
    ) -> list[asyncio.Task[MenuDeliveryResult]]:
        try:
            channel = self.properties.notifications.get_channel(
                notifications_channel_path,
                from_root=True,
            )
        except LookupError:
            return []

        tasks = []

        for chat_id, thread_id in channel.chats:
            tasks.append(
                asyncio.create_task(
                    self.ui_manager.open_menu(
                        menu_id=menu_id,
                        context=menu_context,
                        environment=MenuEnvironment(chat_id=chat_id, thread_id=thread_id),
                        bot=self._bot,
                    ),
                ),
            )

        return tasks

    def send_sessionless_menu_notification(
        self,
        notifications_channel_path: Sequence[str],
        menu_id: str,
        menu_context: MenuContext,
    ) -> list[asyncio.Task[Message]]:
        """Sends a menu to each chat of the notifications channel without a menu session.

        The menu has no session, so it does not expire. Its buttons must not need a session.
        Returns the tasks that send the menu.
        """
        try:
            channel = self.properties.notifications.get_channel(
                notifications_channel_path,
                from_root=True,
            )
        except LookupError:
            return []

        return [
            asyncio.create_task(
                self._send_sessionless_menu(menu_id, menu_context, chat_id, thread_id),
            )
            for chat_id, thread_id in channel.chats
        ]

    async def _send_sessionless_menu(
        self,
        menu_id: str,
        menu_context: MenuContext,
        chat_id: int,
        thread_id: int | None,
    ) -> Message:
        """Renders a menu without a session and sends it to the chat."""
        menu = await self.ui_manager.render_menu(
            menu_id,
            menu_context,
            environment=MenuEnvironment(chat_id=chat_id, thread_id=thread_id),
        )
        return await self.bot.send_rich_message(
            chat_id=chat_id,
            message_thread_id=thread_id,
            rich_message=InputRichMessage(html=menu.text, media=menu.media or None),
            reply_markup=InlineKeyboardMarkup(inline_keyboard=menu.keyboard),
        )

    def send_notification(
        self,
        notifications_channel_path: Sequence[str],
        text: str,
        keyboard: InlineKeyboardMarkup | None = None,
    ) -> list[asyncio.Task[Message]]:
        try:
            channel = self.properties.notifications.get_channel(
                notifications_channel_path,
                from_root=True,
            )
        except LookupError:
            return []

        tasks = []
        for chat_id, thread_id in channel.chats:
            tasks.append(
                asyncio.create_task(
                    self.bot.send_message(
                        chat_id=chat_id,
                        message_thread_id=thread_id,
                        text=text,
                        reply_markup=keyboard,
                    ),
                ),
            )

        return tasks
