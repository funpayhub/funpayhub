from __future__ import annotations


__all__ = ['plugins_router']

from typing import TYPE_CHECKING, Any, Literal
from contextlib import suppress

from aiogram.types import Message, CallbackQuery as Query
from aiogram.filters import Filter

from hubplatform.i18n import Translator
from hubplatform.telegram import Router
from hubplatform.telegram.ui import UIManager, MenuContext
from hubplatform.plugin.source import PluginSource, UrlPluginSource
from hubplatform.telegram.meta import MetaDecodeError
from hubplatform.logging.loggers import telegram as telegram_loggers
from hubplatform.plugin.exceptions import (
    PluginError,
    PluginFetchError,
    PluginInstallationError,
    PluginNotInstalledError,
    PluginVerificationError,
    PluginIdentificationError,
    PluginAlreadyInstalledError,
    PreparedPluginNotFoundError,
)
from hubplatform.telegram.ui.session import MenuFrame
from hubplatform.app.components.telegram.menu_ids import MenuIDs
from hubplatform.telegram.ui.session.storage.exceptions import MenuSessionNotFoundError

from . import builders, callbacks as cbs
from .metas import PluginsListMeta
from .source import TelegramPluginSource


if TYPE_CHECKING:
    from pathlib import Path

    from aiogram import Bot

    from hubplatform.app import HubPlatformApp
    from hubplatform.plugin.manager import PluginsManager


plugins_router = Router(name='hubplatform.plugins')


def _error_text_id(error: Exception) -> str:
    """Return the ID of the error text for the user."""
    match error:
        case PluginAlreadyInstalledError():
            return 'telegram-ui-plugins-error-already_installed'
        case PluginFetchError():
            return 'telegram-ui-plugins-error-fetch'
        case PluginIdentificationError():
            return 'telegram-ui-plugins-error-manifest'
        case PluginVerificationError():
            return 'telegram-ui-plugins-error-verification'
        case _:
            return 'telegram-ui-plugins-error-unknown'


async def _install(manager: PluginsManager, path: Path | str) -> str:
    """Install a prepared plugin and return the ID of the result text.

    :raises PreparedPluginNotFoundError: If there is no prepared plugin at this path.
    """
    try:
        await manager.install_prepared(path)
    except PreparedPluginNotFoundError:
        raise
    except (PluginError, OSError) as e:
        telegram_loggers.ui.warning('Unable to install a plugin.', exc_info=True)
        with suppress(PreparedPluginNotFoundError):
            await manager.discard_prepared(path)
        return _error_text_id(e)
    return 'telegram-ui-plugins-installed'


async def _open_list(
    ui_manager: UIManager, session_id: str | None, environment: Message | Query
) -> None:
    """Send the plugins list again. If its session is gone, send a new list."""
    if session_id is not None:
        with suppress(MenuSessionNotFoundError):
            await ui_manager.clone_session(session_id, environment=environment)
            return
    await ui_manager.open_menu(
        menu_id=MenuIDs.plugins.plugins_list_menu, context=MenuContext(), environment=environment
    )


@plugins_router.callback_query(cbs.OpenPlugin.filter())
async def open_plugin(
    q: Query,
    cbd: cbs.OpenPlugin,
    app: HubPlatformApp,
    ui_manager: UIManager,
    translator: Translator,
) -> None:
    manager = app.plugin_manager
    if cbd.duplicate_index is None:
        plugin = manager.plugins.get(cbd.package_name)
    else:
        duplicates = manager.duplicates.get(cbd.package_name, ())
        plugin = next(iter(duplicates[cbd.duplicate_index :]), None)

    if plugin is None:
        text = translator.translate('telegram-ui-plugins-plugin-not_found')
        await q.answer(text, show_alert=True)
        return

    await ui_manager.replace_menu(
        session_id=cbd.session_id,
        menu_id=MenuIDs.plugins.plugin_menu,
        context=builders.PluginMenuContext(package_name=cbd.package_name, path=str(plugin.path)),
        trigger=q,
        expected_revision=cbd.revision,
    )
    await q.answer()


@plugins_router.callback_query(cbs.TogglePlugin.filter())
async def set_plugin_enabled(
    q: Query,
    cbd: cbs.TogglePlugin,
    app: HubPlatformApp,
    ui_manager: UIManager,
    translator: Translator,
) -> None:
    manager = app.plugin_manager
    if cbd.package_name not in manager.plugins:
        text = translator.translate('telegram-ui-plugins-plugin-not_found')
        await q.answer(text, show_alert=True)
        return

    try:
        if cbd.enabled:
            manager.enable_plugin(cbd.package_name)
        else:
            manager.disable_plugin(cbd.package_name)
    except PluginError:
        telegram_loggers.ui.warning('Unable to enable or disable a plugin.', exc_info=True)
        text = translator.translate('telegram-ui-plugins-plugin-unable_to_save')
        await q.answer(text, show_alert=True)
        return

    text_id = f'telegram-ui-plugins-plugin-{"enabled" if cbd.enabled else "disabled"}'
    await q.answer(translator.translate(text_id))
    async with ui_manager.edit_session(session_id=cbd.session_id, trigger=q, rerender=True):
        pass


@plugins_router.callback_query(cbs.DeletePlugin.filter())
async def delete_plugin(
    q: Query,
    cbd: cbs.DeletePlugin,
    app: HubPlatformApp,
    ui_manager: UIManager,
    translator: Translator,
) -> None:
    try:
        await app.plugin_manager.uninstall(cbd.path)
    except PluginNotInstalledError:
        text = translator.translate('telegram-ui-plugins-plugin-not_found')
        await q.answer(text, show_alert=True)
        return
    except OSError:
        telegram_loggers.ui.warning('Unable to delete a plugin.', exc_info=True)
        text = translator.translate('telegram-ui-plugins-plugin-unable_to_delete')
        await q.answer(text, show_alert=True)
        return

    await q.answer(translator.translate('telegram-ui-plugins-plugin-deleted'), show_alert=True)
    async with ui_manager.edit_session(session_id=cbd.session_id, trigger=q, rerender=True) as s:
        # The list is shorter now, so its last page can be empty.
        s.current = MenuFrame.from_menu_context(
            menu_id=MenuIDs.plugins.plugins_list_menu, menu_context=MenuContext()
        )
        if s.history:
            s.history.pop()


@plugins_router.message(PluginsListMeta.filter(in_reply=True))
async def add_plugin(
    m: Message,
    meta: PluginsListMeta,
    bot: Bot,
    app: HubPlatformApp,
    ui_manager: UIManager,
    translator: Translator,
) -> None:
    source: PluginSource
    try:
        if m.document is not None:
            source = TelegramPluginSource(bot, m.document)
        else:
            source = UrlPluginSource((m.text or '').strip())
    except PluginInstallationError:
        await m.answer(translator.translate('telegram-ui-plugins-error-wrong_input'))
        return

    status = await m.answer(translator.translate('telegram-ui-plugins-preparing'))
    try:
        plugin = await app.plugin_manager.prepare(source)
    except (PluginError, OSError) as e:
        telegram_loggers.ui.warning('Unable to prepare a plugin.', exc_info=True)
        await m.answer(translator.translate(_error_text_id(e)))
        return
    finally:
        with suppress(Exception):
            await bot.delete_message(chat_id=status.chat.id, message_id=status.message_id)

    if plugin.trusted:
        text_id = await _install(app.plugin_manager, plugin.path)
        await m.answer(translator.translate(text_id))
        await _open_list(ui_manager, meta.session_id, m)
        return

    await ui_manager.open_menu(
        menu_id=MenuIDs.plugins.unofficial_plugin_menu,
        context=builders.UnofficialPluginMenuContext(
            plugin_name=plugin.manifest.name,
            path=str(plugin.path),
            return_session_id=meta.session_id,
        ),
        environment=m,
    )


@plugins_router.callback_query(cbs.InstallPreparedPlugin.filter())
async def install_prepared_plugin(
    q: Query,
    cbd: cbs.InstallPreparedPlugin,
    app: HubPlatformApp,
    ui_manager: UIManager,
    translator: Translator,
) -> None:
    try:
        text_id = await _install(app.plugin_manager, cbd.path)
    except PreparedPluginNotFoundError:
        text = translator.translate('telegram-ui-plugins-warning-expired')
        await q.answer(text, show_alert=True)
        return

    await q.answer(translator.translate(text_id), show_alert=True)
    await ui_manager.close_session(cbd.session_id, trigger=q)
    await _open_list(ui_manager, cbd.return_session_id, q)


@plugins_router.callback_query(cbs.DiscardPreparedPlugin.filter())
async def discard_prepared_plugin(
    q: Query,
    cbd: cbs.DiscardPreparedPlugin,
    app: HubPlatformApp,
    ui_manager: UIManager,
    translator: Translator,
) -> None:
    try:
        await app.plugin_manager.discard_prepared(cbd.path)
    except PreparedPluginNotFoundError:
        await q.answer(translator.translate('telegram-ui-plugins-warning-expired'))
        await ui_manager.close_session(cbd.session_id, trigger=q)
        return

    await q.answer()
    await ui_manager.close_session(cbd.session_id, trigger=q)
    await _open_list(ui_manager, cbd.return_session_id, q)
