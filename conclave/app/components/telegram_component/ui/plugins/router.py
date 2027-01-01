from __future__ import annotations


__all__ = ['plugins_router']

from typing import TYPE_CHECKING
from asyncio import gather
from contextlib import suppress

from aiogram.types import (
    Message,
    CallbackQuery as Query,
)

from conclave.platform.i18n import Translator
from conclave.platform.telegram import Router
from conclave.platform.telegram.ui import UIManager, MenuContext
from conclave.platform.plugin.source import PluginSource, UrlPluginSource
from conclave.platform.logging.loggers import telegram as telegram_loggers
from conclave.platform.plugin.exceptions import (
    PluginError,
    PluginFetchError,
    PluginsRepositoryError,
    PluginInstallationError,
    PluginNotInstalledError,
    PluginVerificationError,
    PluginIdentificationError,
    PluginAlreadyInstalledError,
    PreparedPluginNotFoundError,
)
from conclave.platform.telegram.ui.session import MenuFrame
from conclave.platform.telegram.ui.session.storage.exceptions import MenuSessionNotFoundError

from . import (
    builders,
    callbacks as cbs,
)
from .metas import PluginsListMeta
from .source import TelegramPluginSource
from .menu_ids import PluginsMenuIDs


if TYPE_CHECKING:
    from pathlib import Path

    from aiogram import Bot

    from conclave.platform.app import App
    from conclave.platform.plugin.manager import PluginsManager


plugins_router = Router(name='app-telegram_component-ui-plugins')


def _error_text_id(error: Exception) -> str:
    """Return the ID of the error text for the user."""
    match error:
        case PluginAlreadyInstalledError():
            return 'app-telegram_component-ui-plugins-error-already_installed'
        case PluginFetchError():
            return 'app-telegram_component-ui-plugins-error-fetch'
        case PluginIdentificationError():
            return 'app-telegram_component-ui-plugins-error-manifest'
        case PluginVerificationError():
            return 'app-telegram_component-ui-plugins-error-verification'
        case _:
            return 'app-telegram_component-ui-plugins-error-unknown'


async def _install(manager: PluginsManager, path: Path | str, overwrite: bool = False) -> str:
    """Install a prepared plugin and return the ID of the result text.

    :raises PreparedPluginNotFoundError: If there is no prepared plugin at this path.
    """
    try:
        plugin = await manager.install_prepared(path, overwrite=overwrite)
    except PreparedPluginNotFoundError:
        raise
    except (PluginError, OSError) as e:
        telegram_loggers.ui.warning('Unable to install a plugin.', exc_info=True)
        with suppress(PreparedPluginNotFoundError):
            await manager.discard_prepared(path)
        return _error_text_id(e)
    if manager.is_disabled(plugin.manifest.package):
        return 'app-telegram_component-ui-plugins-installed_disabled'
    return 'app-telegram_component-ui-plugins-installed'


async def _open_previous_menu(
    ui_manager: UIManager,
    session_id: str | None,
    environment: Message | Query,
) -> None:
    """Send the menu of the session again. If the session is gone, send the plugins list."""
    if session_id is not None:
        with suppress(MenuSessionNotFoundError):
            await ui_manager.clone_session(session_id, environment=environment)
            return
    await ui_manager.open_menu(
        menu_id=PluginsMenuIDs.plugins_list_menu,
        context=MenuContext(),
        environment=environment,
    )


async def _add_from_source(
    source: PluginSource,
    environment: Message | Query,
    return_session_id: str | None,
    manager: PluginsManager,
    ui_manager: UIManager,
    translator: Translator,
    from_repository: bool = False,
) -> None:
    """Prepare a plugin, then install it or ask the user first.

    :param from_repository: The user chose the plugin in a repository.
        If the plugin is already installed, the user can replace it.
    """
    m = environment.message if isinstance(environment, Query) else environment
    if m is None:
        return

    status = await m.answer(translator.translate('app-telegram_component-ui-plugins-preparing'))
    try:
        plugin = await manager.prepare(source)
    except (PluginError, OSError) as e:
        telegram_loggers.ui.warning('Unable to prepare a plugin.', exc_info=True)
        text_id = _error_text_id(e)
        if from_repository and isinstance(e, PluginFetchError):
            text_id = 'app-telegram_component-ui-plugins-repository_page-unable_to_download'
        await m.answer(translator.translate(text_id))
        return
    finally:
        with suppress(Exception):
            await status.delete()

    installed = manager.plugins.get(plugin.manifest.package) if from_repository else None
    if plugin.trusted and installed is None:
        text_id = await _install(manager, plugin.path)
        await m.answer(translator.translate(text_id))
        await _open_previous_menu(ui_manager, return_session_id, environment)
        return

    await ui_manager.open_menu(
        menu_id=PluginsMenuIDs.confirm_installation_menu,
        context=builders.ConfirmInstallationMenuContext(
            plugin_name=plugin.manifest.name,
            version=str(plugin.manifest.version),
            path=str(plugin.path),
            trusted=plugin.trusted,
            installed_version=str(installed.manifest.version) if installed is not None else None,
            return_session_id=return_session_id,
        ),
        environment=environment,
    )


@plugins_router.callback_query(cbs.OpenPluginCallback.filter())
async def open_plugin(
    q: Query,
    cbd: cbs.OpenPluginCallback,
    app: App,
    ui_manager: UIManager,
    translator: Translator,
) -> None:
    manager = app.plugins_manager
    if cbd.duplicate_index is None:
        plugin = manager.plugins.get(cbd.package_name)
    else:
        duplicates = manager.duplicates.get(cbd.package_name, ())
        plugin = next(iter(duplicates[cbd.duplicate_index :]), None)

    if plugin is None:
        text = translator.translate('app-telegram_component-ui-plugins-plugin-not_found')
        await q.answer(text, show_alert=True)
        return

    await ui_manager.replace_menu(
        session_id=cbd.session_id,
        menu_id=PluginsMenuIDs.plugin_menu,
        context=builders.PluginMenuContext(package_name=cbd.package_name, path=str(plugin.path)),
        trigger=q,
        expected_revision=cbd.revision,
    )
    await q.answer()


@plugins_router.callback_query(cbs.TogglePluginCallback.filter())
async def set_plugin_enabled(
    q: Query,
    cbd: cbs.TogglePluginCallback,
    app: App,
    ui_manager: UIManager,
    translator: Translator,
) -> None:
    manager = app.plugins_manager
    if cbd.package_name not in manager.plugins:
        text = translator.translate('app-telegram_component-ui-plugins-plugin-not_found')
        await q.answer(text, show_alert=True)
        return

    try:
        if cbd.enabled:
            manager.enable_plugin(cbd.package_name)
        else:
            manager.disable_plugin(cbd.package_name)
    except PluginError:
        telegram_loggers.ui.warning('Unable to enable or disable a plugin.', exc_info=True)
        text = translator.translate('app-telegram_component-ui-plugins-plugin-unable_to_save')
        await q.answer(text, show_alert=True)
        return

    text_id = (
        f'app-telegram_component-ui-plugins-plugin-{"enabled" if cbd.enabled else "disabled"}'
    )
    await q.answer(translator.translate(text_id))
    async with ui_manager.edit_session(session_id=cbd.session_id, trigger=q, rerender=True):
        pass


@plugins_router.callback_query(cbs.DeletePluginCallback.filter())
async def delete_plugin(
    q: Query,
    cbd: cbs.DeletePluginCallback,
    app: App,
    ui_manager: UIManager,
    translator: Translator,
) -> None:
    try:
        await app.plugins_manager.uninstall(cbd.path)
    except PluginNotInstalledError:
        text = translator.translate('app-telegram_component-ui-plugins-plugin-not_found')
        await q.answer(text, show_alert=True)
        return
    except OSError:
        telegram_loggers.ui.warning('Unable to delete a plugin.', exc_info=True)
        text = translator.translate('app-telegram_component-ui-plugins-plugin-unable_to_delete')
        await q.answer(text, show_alert=True)
        return

    await q.answer(
        translator.translate('app-telegram_component-ui-plugins-plugin-deleted'),
        show_alert=True,
    )
    async with ui_manager.edit_session(session_id=cbd.session_id, trigger=q, rerender=True) as s:
        # The list is shorter now, so its last page can be empty.
        s.current = MenuFrame.from_menu_context(
            menu_id=PluginsMenuIDs.plugins_list_menu,
            menu_context=MenuContext(),
        )
        if s.history:
            s.history.pop()


@plugins_router.message(PluginsListMeta.filter(in_reply=True))
async def add_plugin(
    m: Message,
    meta: PluginsListMeta,
    bot: Bot,
    app: App,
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
        await m.answer(translator.translate('app-telegram_component-ui-plugins-error-wrong_input'))
        return

    await _add_from_source(source, m, meta.session_id, app.plugins_manager, ui_manager, translator)


@plugins_router.callback_query(cbs.InstallPreparedPluginCallback.filter())
async def install_prepared_plugin(
    q: Query,
    cbd: cbs.InstallPreparedPluginCallback,
    app: App,
    ui_manager: UIManager,
    translator: Translator,
) -> None:
    try:
        text_id = await _install(app.plugins_manager, cbd.path, cbd.overwrite)
    except PreparedPluginNotFoundError:
        text = translator.translate('app-telegram_component-ui-plugins-warning-expired')
        await q.answer(text, show_alert=True)
        return

    await q.answer(translator.translate(text_id), show_alert=True)
    await ui_manager.close_session(cbd.session_id, trigger=q)
    await _open_previous_menu(ui_manager, cbd.return_session_id, q)


@plugins_router.callback_query(cbs.DiscardPreparedPluginCallback.filter())
async def discard_prepared_plugin(
    q: Query,
    cbd: cbs.DiscardPreparedPluginCallback,
    app: App,
    ui_manager: UIManager,
    translator: Translator,
) -> None:
    try:
        await app.plugins_manager.discard_prepared(cbd.path)
    except PreparedPluginNotFoundError:
        await q.answer(translator.translate('app-telegram_component-ui-plugins-warning-expired'))
        await ui_manager.close_session(cbd.session_id, trigger=q)
        return

    await q.answer()
    await ui_manager.close_session(cbd.session_id, trigger=q)
    await _open_previous_menu(ui_manager, cbd.return_session_id, q)


@plugins_router.callback_query(cbs.OpenRepositoryCallback.filter())
async def open_repository(
    q: Query,
    cbd: cbs.OpenRepositoryCallback,
    app: App,
    ui_manager: UIManager,
    translator: Translator,
) -> None:
    if q.message is None:
        return
    # The server can be slow, and Telegram does not wait long for the answer.
    await q.answer(
        translator.translate('app-telegram_component-ui-plugins-repository_page-loading'),
    )
    try:
        repository = app.plugins_manager.repositories_manager.repositories[cbd.repository_id]
        packages = await repository.get_packages()
        names = await repository.get_names(packages) if packages else {}
    except KeyError, PluginsRepositoryError:
        telegram_loggers.ui.warning('Unable to read a plugin repository.', exc_info=True)
        text = translator.translate(
            'app-telegram_component-ui-plugins-repository_page-unavailable',
        )
        await q.message.answer(text)
        return

    await ui_manager.replace_menu(
        session_id=cbd.session_id,
        menu_id=PluginsMenuIDs.repository_menu,
        context=builders.RepositoryMenuContext(
            repository_id=cbd.repository_id,
            plugins=dict(sorted(names.items(), key=lambda i: i[1].casefold())),
        ),
        trigger=q,
        expected_revision=cbd.revision,
    )


@plugins_router.callback_query(cbs.OpenRepositoryPluginCallback.filter())
async def open_repository_plugin(
    q: Query,
    cbd: cbs.OpenRepositoryPluginCallback,
    app: App,
    ui_manager: UIManager,
    translator: Translator,
) -> None:
    if q.message is None:
        return
    await q.answer(
        translator.translate('app-telegram_component-ui-plugins-repository_page-loading'),
    )
    try:
        repository = app.plugins_manager.repositories_manager.repositories[cbd.repository_id]
        manifest, releases = await gather(
            repository.get_manifest(cbd.package_name),
            repository.get_versions(cbd.package_name),
        )
    except KeyError, PluginsRepositoryError:
        telegram_loggers.ui.warning('Unable to read a plugin repository.', exc_info=True)
        text = translator.translate(
            'app-telegram_component-ui-plugins-repository_page-unavailable',
        )
        await q.message.answer(text)
        return

    await ui_manager.replace_menu(
        session_id=cbd.session_id,
        menu_id=PluginsMenuIDs.repository_plugin_menu,
        context=builders.RepositoryPluginMenuContext(
            repository_id=cbd.repository_id,
            manifest=manifest,
            versions=tuple(str(i.version) for i in releases),
        ),
        trigger=q,
        expected_revision=cbd.revision,
    )


@plugins_router.callback_query(cbs.InstallReleaseCallback.filter())
async def install_release(
    q: Query,
    cbd: cbs.InstallReleaseCallback,
    app: App,
    ui_manager: UIManager,
    translator: Translator,
) -> None:
    if q.message is None:
        return
    await q.answer()
    manager = app.plugins_manager
    try:
        repository = manager.repositories_manager.repositories[cbd.repository_id]
        releases = await repository.get_versions(cbd.package_name)
        release = next((i for i in releases if str(i.version) == cbd.version), None)
        source = repository.get_source(release) if release is not None else None
    except KeyError, PluginError:
        telegram_loggers.ui.warning('Unable to read a plugin repository.', exc_info=True)
        text = translator.translate(
            'app-telegram_component-ui-plugins-repository_page-unavailable',
        )
        await q.message.answer(text)
        return

    if source is None:
        text = translator.translate(
            'app-telegram_component-ui-plugins-repository_page-version_not_found',
        )
        await q.message.answer(text)
        return

    await _add_from_source(
        source,
        q,
        cbd.session_id,
        manager,
        ui_manager,
        translator,
        from_repository=True,
    )
