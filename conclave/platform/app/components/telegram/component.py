from __future__ import annotations


__all__ = [
    'TelegramComponent',
    'TelegramComponentExtension',
]

import asyncio
from typing import TYPE_CHECKING
from dataclasses import field, dataclass
from collections.abc import Callable, Awaitable

from aiogram import Bot
from aiogram.types import BotCommand
from pyconfigtree import Properties
from aiogram.client.session.aiohttp import AiohttpSession

from conclave.platform.telegram import Router, Dispatcher
from conclave.platform.telegram.ui import UIManager, UIRegistry, global_ui_manager
from conclave.platform.app.app_component import ComponentExtension, HubPlatformAppComponent
from conclave.platform.telegram.commands import Command, CommandsRegistry, global_commands_registry
from conclave.platform.telegram.callback_data.hash import HashService


if TYPE_CHECKING:
    from conclave.platform.app import HubPlatformApp


class TelegramComponent(HubPlatformAppComponent):
    def __init__(
        self,
        token: str,
        *,
        dispatcher: Dispatcher | None = None,
        ui_manager: UIManager = global_ui_manager(),
        commands_registry: CommandsRegistry = global_commands_registry(),
        proxy: str | None = None,
    ) -> None:
        self._token = token
        self._dispatcher = dispatcher if dispatcher is not None else Dispatcher()
        self._ui_manager = ui_manager
        self._commands_registry = commands_registry
        self._bot = Bot(token=self._token, session=AiohttpSession(proxy=proxy))

        from . import TELEGRAM_APP_ROUTER, TELEGRAM_APP_UI_REGISTRY  # todo: fix it!

        self._dispatcher.include_router(TELEGRAM_APP_ROUTER)
        self._ui_manager.ui_registry.merge_from(TELEGRAM_APP_UI_REGISTRY)

    @property
    def component_name(self) -> str:
        return 'hubplatform.telegram'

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
                    description=i.description or 'no desc'
                )
                for i in self._commands_registry.commands(setup_only=True)
            ]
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
                f'not {type(extension).__name__!r}'
            )

        if extension.ui:
            self.ui_registry.merge_from(*extension.ui)

        if extension.routers:
            self._dispatcher.include_routers(*extension.routers)

        for cmd in extension.commands:
            self._commands_registry.add_command(cmd)

        if extension.setup_call is not None:
            await extension.setup_call(self)

    async def setup(self, app: HubPlatformApp) -> None:
        context = app.app_context
        name = self.component_name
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


@dataclass
class TelegramComponentExtension(ComponentExtension):
    ui: list[UIRegistry] = field(default_factory=list)
    commands: list[Command] = field(default_factory=list)
    routers: list[Router] = field(default_factory=list)
    setup_call: Callable[[TelegramComponent], Awaitable[None]] | None = None
