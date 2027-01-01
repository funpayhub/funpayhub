from __future__ import annotations


__all__ = [
    'TelegramComponent',
    'TelegramComponentExtension',
]

import os
import asyncio
from dataclasses import field, dataclass
from collections.abc import Callable, Sequence, Awaitable
from importlib.resources import files

from aiogram import Bot
from pyconfigtree import Properties
from aiogram.types import Message, BotCommand, InputRichMessage, InlineKeyboardMarkup
from aiogram.client.session.aiohttp import AiohttpSession

from conclave.platform.app import App
from conclave.platform.i18n import _locale_sources
from conclave.platform.telegram import Router, Dispatcher
from conclave.platform.telegram.ui import (
    UIManager,
    UIRegistry,
    MenuContext,
    MenuEnvironment,
    MenuDeliveryResult,
    global_ui_manager,
)
from conclave.platform.app.app_component import AppComponent, ComponentExtension
from conclave.platform.telegram.commands import Command, CommandsRegistry, global_commands_registry
from conclave.platform.telegram.callback_data.hash import HashService

from .ui.other import router as bot_description_router
from .properties import TelegramProperties
from .ui.updates import (
    router as updates_router,
    registry as updates_registry,
)
from .middlewares import AccessControlMiddleware
from .ui.commands import router as commands_router
from .ui.main_menu import (
    router as main_menu_ui_router,
    registry as main_menu_ui_registry,
)
from .ui.components import registry as components_ui_registry
from .ui.notifications import (
    router as notifications_ui_router,
    registry as notifications_ui_registry,
)
from .ui.general.router import ui_router
from .ui.plugins.router import plugins_router
from .ui.general.builders import basic_ui_registry
from .ui.plugins.builders import plugins_ui_registry
from .ui.properties.router import props_router
from .ui.properties.builders import properties_ui_registry
from .ui.expressions.builders import expressions_ui_registry
from .ui.goods_sources.router import goods_sources_router
from .ui.goods_sources.builders import goods_sources_ui_registry
from .middlewares.unknown_sesion import UnknownSessionMiddleware
from .middlewares.unexpected_error import UnexpectedErrorMiddleware


class TelegramComponent(AppComponent):
    def __init__(
        self,
        properties: TelegramProperties,
        *,
        dispatcher: Dispatcher | None = None,
        ui_manager: UIManager = global_ui_manager(),
        commands_registry: CommandsRegistry = global_commands_registry(),
    ) -> None:
        self._properties = properties
        self._token = os.environ.get('TELEGRAM_TOKEN', properties.bot.token.value)
        self._dispatcher = dispatcher if dispatcher is not None else Dispatcher()
        self._ui_manager = ui_manager
        self._commands_registry = commands_registry
        self._bot = Bot(
            token=self._token,
            session=AiohttpSession(proxy=properties.bot.proxy.value or None),
        )

        access_control_mdw = AccessControlMiddleware(properties)
        self.dispatcher.message.outer_middleware._middlewares.insert(0, access_control_mdw)
        self.dispatcher.callback_query.outer_middleware._middlewares.insert(0, access_control_mdw)
        self.dispatcher.callback_query.outer_middleware(UnexpectedErrorMiddleware())
        self.dispatcher.callback_query.outer_middleware(UnknownSessionMiddleware())

        self.dispatcher.include_routers(
            props_router,
            goods_sources_router,
            plugins_router,
            ui_router,
            commands_router,
            bot_description_router,
            main_menu_ui_router,
            notifications_ui_router,
            updates_router,
        )
        self.ui_registry.merge_from(
            properties_ui_registry,
            expressions_ui_registry,
            goods_sources_ui_registry,
            plugins_ui_registry,
            basic_ui_registry,
            notifications_ui_registry,
            main_menu_ui_registry,
            components_ui_registry,
            updates_registry,
        )

    @property
    def component_name(self) -> str:
        return 'app-telegram_component'

    @property
    def properties(self) -> TelegramProperties:
        return self._properties

    @property
    def token(self) -> str:
        return self._token

    @property
    def bot(self) -> Bot:
        return self._bot

    @property
    def dispatcher(self) -> Dispatcher:
        return self._dispatcher

    @property
    def ui_manager(self) -> UIManager:
        return self._ui_manager

    @property
    def ui_registry(self) -> UIRegistry:
        return self._ui_manager.ui_registry

    @property
    def hash_service(self) -> HashService:
        return self._ui_manager.hash_service

    @property
    def commands_registry(self) -> CommandsRegistry:
        return self._commands_registry

    async def run(self) -> None:
        await self._bot.delete_webhook(drop_pending_updates=True)
        await self._bot.set_my_commands(
            commands=[
                BotCommand(
                    command=i.command,
                    description=i.description or 'no desc',
                )
                for i in self._commands_registry.commands(setup_only=True)
            ],
        )
        await self._dispatcher.start_polling(self._bot, handle_signals=False)

    def stop(self) -> None:
        if self._dispatcher._stop_signal is None:
            self._dispatcher._stop_signal = asyncio.Event()
        self._dispatcher._stop_signal.set()

    async def wait_stop(self) -> None:
        if self._dispatcher._stopped_signal is None:
            self._dispatcher._stopped_signal = asyncio.Event()
        await self._dispatcher._stopped_signal.wait()

    async def install_extension(self, extension: ComponentExtension) -> None:
        if not isinstance(extension, TelegramComponentExtension):
            raise TypeError(
                f'Telegram component expects TelegramComponentExtension, '
                f'not {type(extension).__name__!r}',
            )

        if extension.ui:
            self.ui_registry.merge_from(*extension.ui)

        if extension.routers:
            self._dispatcher.include_routers(*extension.routers)

        for cmd in extension.commands:
            self._commands_registry.add_command(cmd)

        if extension.setup_call is not None:
            await extension.setup_call(self)

    async def setup(self, app: App) -> None:
        app.properties.attach_node(self._properties)

        context = app.app_context
        name = self.component_name
        context.provide(name, 'telegram_properties', self._properties)
        context.provide(name, 'telegram_component', self)

        context.require(name, 'properties', lambda v: isinstance(v, Properties))
        context.require(name, 'telegram', lambda v: v is self)
        context.require(name, 'telegram_dispatcher', lambda v: v is self.dispatcher)
        context.require(name, 'telegram_bot', lambda v: v is self.bot)
        context.require(name, 'telegram_ui_manager', lambda v: v is self.ui_manager)
        context.require(name, 'telegram_ui_registry', lambda v: v is self.ui_registry)
        context.require(name, 'telegram_hash_service', lambda v: v is self.hash_service)

        context.provide(name, 'telegram', self)
        context.provide(name, 'telegram_dispatcher', self.dispatcher)
        context.provide(name, 'telegram_bot', self.bot)
        context.provide(name, 'telegram_ui_manager', self.ui_manager)
        context.provide(name, 'telegram_ui_registry', self.ui_registry)
        context.provide(name, 'telegram_hash_service', self.hash_service)

        # tmp
        context.provide(name, 'ui_manager', self.ui_manager)
        context.provide(name, 'ui_registry', self.ui_registry)
        context.provide(name, 'commands_registry', self.commands_registry)
        context.provide(name, 'hash_service', self.hash_service)
        self._ui_manager.ui_registry._context = context
        self._dispatcher.workflow_data = context  # type: ignore[assignment]  # stupid aiogram

        # todo: fix
        for source in _locale_sources(files('conclave.app.components.telegram_component')):
            app.translator.add_translations(source)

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


@dataclass
class TelegramComponentExtension(ComponentExtension):
    ui: list[UIRegistry] = field(default_factory=list)
    commands: list[Command] = field(default_factory=list)
    routers: list[Router] = field(default_factory=list)
    setup_call: Callable[[TelegramComponent], Awaitable[None]] | None = None
