from __future__ import annotations

from aiogram.types import Message
from aiogram.filters import Command
from conclave.platform.app import HubPlatformApp
from conclave.platform.runtime import ExitCodes
from conclave.platform.telegram import Router
from conclave.platform.telegram.ui import UIManager, MenuContext
from conclave.platform.app.components.telegram.menu_ids import PropertiesMenuIDs
from conclave.platform.app.components.telegram.properties.builders import NodeMenuContext

from .main_menu_ui.menu_ids import MainMenuUIIds


router = Router(name='app:telegram_commands')


@router.message(Command('menu'))
@router.message(Command('start'))
async def send_properties_menu(m: Message, telegram_ui_manager: UIManager) -> None:
    await telegram_ui_manager.open_menu(
        menu_id=MainMenuUIIds.main_menu,
        context=MenuContext(),
        environment=m,
    )


@router.message(Command('settings'))
async def send_settings_menu(m: Message, telegram_ui_manager: UIManager) -> None:
    await telegram_ui_manager.open_menu(
        menu_id=PropertiesMenuIDs.properties_menu,
        context=NodeMenuContext(node_path=[]),
        environment=m,
    )


@router.message(Command('restart'))
async def shutdown(m: Message, app: HubPlatformApp) -> None:
    app.stop(ExitCodes.RESTART)


@router.message(Command('restart_safe'))
async def restart_safe(m: Message, app: HubPlatformApp) -> None:
    app.stop(ExitCodes.RESTART_SAFE)


@router.message(Command('restart_normal'))
async def restart_normal(m: Message, app: HubPlatformApp) -> None:
    app.stop(ExitCodes.RESTART_NORMAL)
