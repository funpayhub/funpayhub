from __future__ import annotations

import sys
import html
import random
from typing import TYPE_CHECKING

from conclave.platform.i18n import i
from conclave.platform.runtime import ExitCodes
from conclave.platform.telegram.ui import (
    Button,
    MenuSpec,
    UIRegistry,
    MenuContext,
    MenuBuildContext,
    MenuBuildingSpec,
    KeyboardBlockSpec,
)

from ..updates import CheckForUpdatesCallback
from .menu_ids import MainMenuUIMenuIDs
from .callbacks import StopAppCallback
from ..components import ComponentsUIMenuIDs
from ..general.widgets import confirmable_button
from ..notifications.ui import NotificationsMenuContext
from ..plugins.menu_ids import PluginsMenuIDs
from ..general.callbacks import OpenMenuCallback
from ..general.finalizers import StripAndNavigationFinalizer
from ..properties.builders import NodeMenuContext
from ..properties.menu_ids import PropertiesMenuIDs
from ..expressions.menu_ids import ExpressionsMenuIDs
from ..goods_sources.menu_ids import GoodsSourcesMenuIDs
from ..notifications.menu_ids import NotificationsUIMenuIDs


if TYPE_CHECKING:
    from aiogram import Bot

    from conclave.platform.app import App
    from conclave.platform.telegram.callback_data.hash import HashService


APP_NAME = 'Conclave'

GREETINGS = (
    '👋 Чем займёмся сегодня?',
    '☕️ С чего начнём?',
    '🚀 Куда отправимся?',
    '🛠 Что будем настраивать?',
    '🤔 Что нужно сделать?',
    '✨ Готов к работе, что делаем?',
    '🎯 Какая задача на сегодня?',
    '📈 Поднимем продажи?',
    '🧭 Куда держим курс?',
    '😎 Всё под контролем, что дальше?',
    '🔧 Что подкрутим?',
    '💡 Есть идеи? Выбирайте раздел',
    '🌟 Рад вас видеть! Чем помочь?',
    '🕹 Выбирайте, я слушаю',
    '📋 Что в планах?',
    '🐾 Куда заглянем?',
    '🍀 Пусть сегодня всё продаётся! С чего начнём?',
    '⚡️ Погнали! Что открываем?',
    '🧩 Какой раздел нужен?',
    '🎛 Что будем менять?',
    '🌙 Даже ночью на посту, что нужно?',
    '🦾 Работаю без выходных, что делаем?',
    '📦 Что сегодня в работе?',
    '🔍 Что ищем?',
    '🎉 Отличный день для продаж! Куда идём?',
    '🧘 Спокойно, всё работает, что посмотрим?',
)


def _code_or_dash(value: int | None) -> str:
    return f'<code>{value}</code>' if value is not None else '—'


async def _username(bot: Bot, user_id: int | None) -> str:
    if user_id is None:
        return '—'
    try:
        chat = await bot.get_chat(user_id)
    except Exception:
        return '—'
    return f'@{html.escape(chat.username)}' if chat.username else '—'


def is_safe_mode() -> bool:
    """Whether the launcher started the app in safe mode."""
    return '--safe' in sys.argv


def _power_buttons(ctx: MenuContext) -> list[Button]:
    """Shutdown, restart and safe / normal restart buttons (with confirmations)."""
    if is_safe_mode():
        mode_id, mode_text, mode_code = (
            'restart_normal',
            '🔓 Норм. режим',
            ExitCodes.RESTART_NORMAL,
        )
    else:
        mode_id, mode_text, mode_code = 'restart_safe', '🛡 Безоп. режим', ExitCodes.RESTART_SAFE

    buttons = [
        ('shutdown', '🛑 Выкл.', ExitCodes.SHUTDOWN, 'danger'),
        ('restart', '🔄 Перезапуск', ExitCodes.RESTART, None),
        (mode_id, mode_text, mode_code, None),
    ]
    return [
        button
        for button_id, text, exit_code, style in buttons
        for button in confirmable_button(
            id=f'app-telegram_component-ui-main_menu-{button_id}',
            ctx=ctx,
            text=text,
            callback_data=StopAppCallback(exit_code=exit_code),
            style=style,
            cancel_button_text='❌',
        )
    ]


registry = UIRegistry()


@registry.add_menu_builder(menu_id=MainMenuUIMenuIDs.main_menu)
async def build_main_menu(
    ctx: MenuBuildContext[MenuContext],
    app: App,
    telegram_bot: Bot,
    hash_service: HashService,
) -> MenuBuildingSpec:
    menu = MenuSpec()
    check_for_updates_button = Button(
        button_id='app-telegram_component-ui-main_menu-check_for_updates',
        text='🔄 Проверить обновления',
        callback_data=CheckForUpdatesCallback(),
    )
    power_buttons = ' '.join(i.to_html(hash_service) for i in _power_buttons(ctx.context))
    menu.header_text = (
        '<table compact>'
        f'<tr><td align="center"><b>💠 {APP_NAME} {app.version}</b></td></tr>'
        f'<tr><td align="center">{check_for_updates_button.to_html(hash_service)}</td></tr>'
        f'<tr><td align="center">{power_buttons}</td></tr>'
        '</table>'
    )

    body = ''
    if app.plugins_manager.safe_mode:
        body += (
            '<blockquote><b>🛡 Безопасный режим</b><br/>'
            'Приложение работает в безопасном режиме, поэтому плагины отключены. '
            'Чтобы они снова заработали, нажмите «🔓 Норм. режим».</blockquote>'
        )

    env = ctx.environment
    if env is not None and env.chat_id is not None:
        username = await _username(telegram_bot, env.actor_id)
        body += (
            '<table bordered compact>'
            f'<tr><td>🆔 ID чата</td><td>{_code_or_dash(env.chat_id)}</td></tr>'
            f'<tr><td>🧵 ID топика</td><td>{_code_or_dash(env.thread_id)}</td></tr>'
            f'<tr><td>👤 Имя пользователя</td><td>{username}</td></tr>'
            f'<tr><td>🪪 ID пользователя</td><td>{_code_or_dash(env.actor_id)}</td></tr>'
            '</table>'
            '<hr/>'
        )
    body += f'<p><i>{random.choice(GREETINGS)}</i></p>'
    menu.body_text = body

    menu.main_keyboard.append(
        KeyboardBlockSpec.callback_button(
            block_id='app-telegram_component-ui-main_menu-open_properties',
            text=i('⚙️ Настройки'),
            callback_data=OpenMenuCallback(
                menu_id=PropertiesMenuIDs.properties_menu,
                context=NodeMenuContext(node_path=[]).dump(),
            ),
        ),
    )

    menu.main_keyboard.append(
        KeyboardBlockSpec.callback_button(
            block_id='app-telegram_component-ui-main_menu-open_components',
            text=i('🔌 Интеграции'),
            callback_data=OpenMenuCallback(
                menu_id=ComponentsUIMenuIDs.components_menu,
                context=MenuContext().dump(),
            ),
        ),
    )

    menu.main_keyboard.append(
        KeyboardBlockSpec.callback_button(
            block_id='app-telegram_component-ui-main_menu-open_current_chat_notifications',
            text=i('🔔 Уведомления'),
            callback_data=OpenMenuCallback(
                menu_id=NotificationsUIMenuIDs.current_chat_notifications,
                context=NotificationsMenuContext(category_path=[]).dump(),
            ),
        ),
    )

    menu.main_keyboard.append(
        KeyboardBlockSpec.callback_button(
            block_id='app-telegram_component-ui-main_menu-open_goods_sources',
            text=i('📦 Источники товаров'),
            callback_data=OpenMenuCallback(
                menu_id=GoodsSourcesMenuIDs.sources_list_menu,
                context=MenuContext().dump(),
            ),
        ),
    )

    menu.main_keyboard.append(
        KeyboardBlockSpec.callback_button(
            block_id='app-telegram_component-ui-main_menu-open_expressions_list',
            text=i('♾️ Выражения'),
            callback_data=OpenMenuCallback(
                menu_id=ExpressionsMenuIDs.situations_list_menu,
                context=MenuContext().dump(),
            ),
        ),
    )

    menu.main_keyboard.append(
        KeyboardBlockSpec.callback_button(
            block_id='app-telegram_component-ui-main_menu-open_plugins',
            text=i('🧩 Плагины'),
            callback_data=OpenMenuCallback(
                menu_id=PluginsMenuIDs.plugins_list_menu,
                context=MenuContext().dump(),
            ),
        ),
    )

    return MenuBuildingSpec(menu=menu, finalizer=StripAndNavigationFinalizer())
