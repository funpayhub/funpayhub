from __future__ import annotations


__all__ = [
    'PluginMenuContext',
    'UnofficialPluginMenuContext',
    'plugins_ui_registry',
]

from typing import TYPE_CHECKING, Literal
from html import escape

from hubplatform.i18n import I18nString, Translator
from hubplatform.telegram.ui import (
    Button,
    MenuSpec,
    UIRegistry,
    MenuContext,
    MenuBuildContext,
    MenuBuildingSpec,
    KeyboardBlockSpec,
)
from hubplatform.plugin.stages import FailedPlugin, VerifiedPlugin
from hubplatform.plugin.exceptions import PluginVerificationError, PluginIdentificationError
from hubplatform.app.components.telegram.menu_ids import MenuIDs
from hubplatform.app.components.telegram.ui.widgets import confirmable_button
from hubplatform.app.components.telegram.ui.finalizers import StripAndNavigationFinalizer

from . import callbacks as cbs
from .metas import PluginsListMeta


if TYPE_CHECKING:
    from hubplatform.app import HubPlatformApp
    from hubplatform.plugin.manager import PluginsManager


MAX_DESCRIPTION_LENGTH = 1000
MAX_ERROR_LENGTH = 500
MAX_REQUIREMENTS = 50
MAX_REQUIREMENT_LENGTH = 200

plugins_ui_registry = UIRegistry()


class PluginMenuContext(MenuContext):
    """Context of the plugin menu.

    :param package_name: Package name of the plugin.
    :param path: Path to the plugin folder. It tells the copies of a plugin apart.
    """

    package_name: str
    path: str


class UnofficialPluginMenuContext(MenuContext):
    """Context of the warning about an unofficial plugin.

    :param plugin_name: Name of the plugin.
    :param path: Path to the prepared plugin.
    :param return_session_id: Session with the plugins list, or ``None`` if there is none.
    """

    plugin_name: str
    path: str
    return_session_id: str | None


def _is_running(manager: PluginsManager, plugin: VerifiedPlugin | FailedPlugin) -> bool:
    """Check if this version of the plugin is running."""
    running = manager.instantiated_plugins.get(plugin.manifest.package)
    return running is not None and running.manifest == plugin.manifest


def _plugin_button(
    manager: PluginsManager,
    plugin: VerifiedPlugin | FailedPlugin,
    duplicate_index: int | None = None,
) -> KeyboardBlockSpec:
    """Return the button of a plugin or of its duplicate."""
    package = plugin.manifest.package
    disabled = manager.is_disabled(package)

    style: Literal['danger', 'success'] | None = None
    if isinstance(plugin, FailedPlugin):
        style = 'danger'
    elif _is_running(manager, plugin) and not disabled:
        style = 'success'

    return KeyboardBlockSpec.callback_button(
        block_id=f'hubplatform.plugins.open_plugin.{package}.{duplicate_index}',
        text=f'{"⏸️ " if disabled else ""}{escape(plugin.manifest.name)}',
        callback_data=cbs.OpenPlugin(package_name=package, duplicate_index=duplicate_index),
        style=style,
    )


@plugins_ui_registry.add_menu_builder(
    menu_id=MenuIDs.plugins.plugins_list_menu,
    context_type=MenuContext,
)
async def build_plugins_list_menu(
    ctx: MenuBuildContext[MenuContext], app: HubPlatformApp, translator: Translator
) -> MenuBuildingSpec:
    manager = app.plugin_manager
    duplicates = manager.duplicates
    menu = MenuSpec()
    menu.header_text = f'<h2>{translator.translate("telegram-ui-plugins-list-title")}</h2>'
    menu.body_text = translator.translate('telegram-ui-plugins-list-description')
    menu.footer_text = translator.translate('telegram-ui-plugins-list-reply_hint')
    # The user can reply to a message with this meta to add a plugin.
    menu.metas.add(PluginsListMeta(session_id=ctx.session.session_id if ctx.session else None))

    # A duplicate can stay after the original plugin is deleted.
    for package in dict.fromkeys((*manager.plugins, *duplicates)):
        if package in manager.plugins:
            menu.main_keyboard.append(_plugin_button(manager, manager.plugins[package]))
        for index, duplicate in enumerate(duplicates.get(package, ())):
            menu.main_keyboard.append(_plugin_button(manager, duplicate, index))

    return MenuBuildingSpec(menu=menu, finalizer=StripAndNavigationFinalizer())


@plugins_ui_registry.add_menu_builder(
    menu_id=MenuIDs.plugins.plugin_menu,
    context_type=PluginMenuContext,
)
async def build_plugin_menu(
    ctx: MenuBuildContext[PluginMenuContext], app: HubPlatformApp, translator: Translator
) -> MenuBuildingSpec:
    tr = translator.translate
    manager = app.plugin_manager
    package = ctx.context.package_name
    original = manager.plugins.get(package)
    duplicates = manager.duplicates.get(package, ())
    copies = (*duplicates, original) if original is not None else duplicates
    plugin = next((i for i in copies if str(i.path) == ctx.context.path), None)

    menu = MenuSpec()
    if plugin is None:
        menu.header_text = f'<h2>🧩 {tr("telegram-ui-plugins-plugin-title")}</h2>'
        menu.body_text = f'<p>{tr("telegram-ui-plugins-plugin-not_found")}</p>'
        return MenuBuildingSpec(menu=menu, finalizer=StripAndNavigationFinalizer())

    manifest = plugin.manifest
    disabled = manager.is_disabled(package)
    if plugin is not original:
        status = 'duplicate' if original is not None else 'last_duplicate'
    elif isinstance(plugin, FailedPlugin):
        match plugin.error:
            case PluginIdentificationError():
                status = 'wrong_app_version'
            case PluginVerificationError():
                status = 'not_verified'
            case _:
                status = 'failed'
    elif _is_running(manager, plugin):
        status = 'stopping' if disabled else 'running'
    elif disabled:
        status = 'disabled'
    elif manager.safe_mode:
        status = 'safe_mode'
    elif manager.dependencies_error is not None:
        status = 'dependencies_error'
    else:
        status = 'starting'

    description = manifest.description.strip()
    if len(description) > MAX_DESCRIPTION_LENGTH:
        description = f'{description[:MAX_DESCRIPTION_LENGTH].rstrip()}...'
    if description:
        description = escape(description).replace('\n', '<br/>')
    else:
        description = f'<i>{tr("telegram-ui-plugins-plugin-no_description")}</i>'

    rows = [('version', escape(str(manifest.version)))]
    if isinstance(plugin, VerifiedPlugin):
        source = 'official' if plugin.trusted else 'unofficial'
        rows.append(('source', tr(f'telegram-ui-plugins-plugin-{source}')))
    rows.append(('folder', f'<code>{escape(str(plugin.path.absolute()))}</code>'))

    details = [
        ('package', f'<code>{escape(package)}</code>'),
        ('app_version', f'<code>{escape(str(manifest.app_version)) or "—"}</code>'),
    ]
    if isinstance(plugin, FailedPlugin):
        details.append(('error', escape(str(plugin.error)[:MAX_ERROR_LENGTH])))

    table, details_table = (
        ''.join(
            f'<tr><td>{tr(f"telegram-ui-plugins-plugin-{k}")}</td><td>{v}</td></tr>' for k, v in i
        )
        for i in (rows, details)
    )

    # A link can contain a password or a token, so the menu does not show it.
    requirements = [
        f'<code>{escape((str(i) if i.url is None else i.name)[:MAX_REQUIREMENT_LENGTH])}</code>'
        f'{"" if i.url is None else f" ({tr('telegram-ui-plugins-plugin-from_link')})"}'
        for i in manifest.dependencies[:MAX_REQUIREMENTS]
    ]
    if not requirements:
        requirements.append(tr('telegram-ui-plugins-plugin-no_requirements'))
    elif len(manifest.dependencies) > MAX_REQUIREMENTS:
        hidden = len(manifest.dependencies) - MAX_REQUIREMENTS
        requirements.append(f'{tr("telegram-ui-plugins-plugin-more_requirements")}: {hidden}')
    details_table += (
        f'<tr><th colspan="2">{tr("telegram-ui-plugins-plugin-requirements")}</th></tr>'
        + ''.join(f'<tr><td colspan="2">{i}</td></tr>' for i in requirements)
    )

    menu.header_text = f'<h2>🧩 {escape(manifest.name)}</h2>'
    menu.body_text = (
        f'<blockquote>{description}</blockquote>{tr(f"telegram-ui-plugins-status-{status}")}'
    )
    if isinstance(plugin, FailedPlugin) and plugin is original and disabled:
        menu.body_text += tr('telegram-ui-plugins-status-also_disabled')
    menu.body_text += (
        f'<table bordered compact>{table}</table>'
        f'<details><summary>{tr("telegram-ui-plugins-plugin-details")}</summary>'
        f'<table bordered compact>{details_table}</table></details>'
    )

    # The manager enables and disables the original plugin, not its copies.
    if plugin is original:
        menu.main_keyboard.append(
            KeyboardBlockSpec.callback_button(
                block_id='hubplatform.plugins.set_plugin_enabled',
                text=tr(f'telegram-ui-plugins-plugin-{"enable" if disabled else "disable"}'),
                callback_data=cbs.TogglePlugin(package_name=package, enabled=disabled),
                style='success' if disabled else None,
            )
        )
    menu.main_keyboard.append(
        KeyboardBlockSpec.prerendered_block(
            block_id='hubplatform.plugins.delete_plugin',
            block=confirmable_button(
                id='delete_plugin',
                ctx=ctx.context,
                text=tr('telegram-ui-plugins-plugin-delete'),
                callback_data=cbs.DeletePlugin(path=ctx.context.path),
                style='danger',
            ),
        )
    )
    return MenuBuildingSpec(menu=menu, finalizer=StripAndNavigationFinalizer())


@plugins_ui_registry.add_menu_builder(
    menu_id=MenuIDs.plugins.unofficial_plugin_menu,
    context_type=UnofficialPluginMenuContext,
)
async def build_unofficial_plugin_menu(
    ctx: MenuBuildContext[UnofficialPluginMenuContext], translator: Translator
) -> MenuSpec:
    menu = MenuSpec()
    menu.header_text = f'<h2>{translator.translate("telegram-ui-plugins-warning-title")}</h2>'
    menu.body_text = (
        f'<p>{translator.translate("telegram-ui-plugins-warning-plugin")}: '
        f'<b>{escape(ctx.context.plugin_name)}</b></p>'
        f'{translator.translate("telegram-ui-plugins-warning-description")}'
    )
    menu.footer_keyboard.append(
        KeyboardBlockSpec.prerendered_block(
            block_id='hubplatform.plugins.unofficial_plugin_actions',
            block=[
                Button(
                    button_id='install',
                    text=translator.translate('telegram-ui-plugins-warning-install'),
                    callback_data=cbs.InstallPreparedPlugin(
                        path=ctx.context.path,
                        return_session_id=ctx.context.return_session_id,
                    ),
                    style='danger',
                ),
                Button(
                    button_id='cancel',
                    text=I18nString(key='telegram-ui-basic-widgets-cancel', fallback='Отмена'),
                    callback_data=cbs.DiscardPreparedPlugin(
                        path=ctx.context.path,
                        return_session_id=ctx.context.return_session_id,
                    ),
                ),
            ],
        )
    )
    return menu
