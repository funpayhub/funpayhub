from __future__ import annotations


__all__ = [
    'PluginMenuContext',
    'ConfirmInstallationMenuContext',
    'RepositoryMenuContext',
    'RepositoryPluginMenuContext',
    'plugins_ui_registry',
]

from typing import TYPE_CHECKING, Literal
from html import escape

from conclave.platform.i18n import Translator, i
from conclave.platform.telegram.ui import (
    Button,
    MenuSpec,
    UIRegistry,
    MenuContext,
    MenuBuildContext,
    MenuBuildingSpec,
    KeyboardBlockSpec,
)
from conclave.platform.plugin.stages import FailedPlugin, VerifiedPlugin
from conclave.platform.plugin.manifest import PluginManifest
from conclave.platform.plugin.exceptions import PluginVerificationError, PluginIdentificationError

from . import callbacks as cbs
from .metas import PluginsListMeta
from .menu_ids import PluginsMenuIDs
from ..general.widgets import confirmable_button
from ..general.callbacks import OpenMenuCallback
from ..general.finalizers import StripAndNavigationFinalizer


if TYPE_CHECKING:
    from conclave.platform.app import App
    from conclave.platform.plugin.manager import PluginsManager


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


class ConfirmInstallationMenuContext(MenuContext):
    """Context of the question about the installation of a prepared plugin.

    :param plugin_name: Name of the plugin.
    :param version: Version of the prepared plugin.
    :param path: Path to the prepared plugin.
    :param trusted: ``False`` if the menu must show a warning about an unofficial plugin.
    :param installed_version: Version to replace, or ``None`` if there is nothing to replace.
    :param return_session_id: Session with the previous menu, or ``None`` if there is none.
    """

    plugin_name: str
    version: str
    path: str
    trusted: bool
    installed_version: str | None
    return_session_id: str | None


class RepositoryMenuContext(MenuContext):
    """Context of the list of plugins from a repository.

    :param repository_id: Repository ID.
    :param plugins: Names of the plugins by package names.
    """

    repository_id: str
    plugins: dict[str, str]


class RepositoryPluginMenuContext(MenuContext):
    """Context of the menu of a plugin from a repository.

    :param repository_id: Repository ID.
    :param manifest: Manifest of the newest version.
    :param versions: Available versions, the newest version first.
    """

    repository_id: str
    manifest: PluginManifest
    versions: tuple[str, ...]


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
        block_id=f'app-telegram_component-ui-plugins-open_plugin-{package}-{duplicate_index}',
        text=f'{"⏸️ " if disabled else ""}{escape(plugin.manifest.name)}',
        callback_data=cbs.OpenPluginCallback(
            package_name=package,
            duplicate_index=duplicate_index,
        ),
        style=style,
    )


def _description(manifest: PluginManifest, translator: Translator) -> str:
    """Return the quote with the description of a plugin."""
    description = manifest.description.strip()
    if len(description) > MAX_DESCRIPTION_LENGTH:
        description = f'{description[:MAX_DESCRIPTION_LENGTH].rstrip()}...'
    if description:
        description = escape(description).replace('\n', '<br/>')
    else:
        text = translator.translate('app-telegram_component-ui-plugins-plugin-no_description')
        description = f'<i>{text}</i>'
    return f'<blockquote>{description}</blockquote>'


def _table_rows(rows: list[tuple[str, str]], translator: Translator) -> str:
    """Return table rows from pairs of a text ID and a value."""
    return ''.join(
        f'<tr><td>{translator.translate(f"app-telegram_component-ui-plugins-plugin-{k}")}</td><td>{v}</td></tr>'
        for k, v in rows
    )


def _details(
    manifest: PluginManifest,
    translator: Translator,
    error: Exception | None = None,
) -> str:
    """Return the folded block with technical data of a plugin."""
    tr = translator.translate
    rows = [
        ('package', f'<code>{escape(manifest.package)}</code>'),
        ('app_version', f'<code>{escape(str(manifest.app_version)) or "—"}</code>'),
    ]
    if error is not None:
        rows.append(('error', escape(str(error)[:MAX_ERROR_LENGTH])))

    # A link can contain a password or a token, so the menu does not show it.
    from_link = tr('app-telegram_component-ui-plugins-plugin-from_link')
    requirements = [
        f'<code>{escape((str(i) if i.url is None else i.name)[:MAX_REQUIREMENT_LENGTH])}</code>'
        f'{"" if i.url is None else f" ({from_link})"}'
        for i in manifest.dependencies[:MAX_REQUIREMENTS]
    ]
    if not requirements:
        requirements.append(tr('app-telegram_component-ui-plugins-plugin-no_requirements'))
    elif len(manifest.dependencies) > MAX_REQUIREMENTS:
        hidden = len(manifest.dependencies) - MAX_REQUIREMENTS
        requirements.append(
            f'{tr("app-telegram_component-ui-plugins-plugin-more_requirements")}: {hidden}',
        )
    requirements_rows = ''.join(f'<tr><td colspan="2">{i}</td></tr>' for i in requirements)
    return (
        f'<details><summary>{tr("app-telegram_component-ui-plugins-plugin-details")}</summary>'
        f'<table bordered compact>{_table_rows(rows, translator)}'
        '<tr><th colspan="2">'
        f'{tr("app-telegram_component-ui-plugins-plugin-requirements")}</th></tr>'
        f'{requirements_rows}</table></details>'
    )


@plugins_ui_registry.add_menu_builder(
    menu_id=PluginsMenuIDs.plugins_list_menu,
    context_type=MenuContext,
)
async def build_plugins_list_menu(
    ctx: MenuBuildContext[MenuContext],
    app: App,
    translator: Translator,
) -> MenuBuildingSpec:
    manager = app.plugins_manager
    duplicates = manager.duplicates
    menu = MenuSpec()
    menu.header_text = (
        f'<h2>{translator.translate("app-telegram_component-ui-plugins-list-title")}</h2>'
    )
    menu.body_text = translator.translate('app-telegram_component-ui-plugins-list-description')
    menu.footer_text = translator.translate('app-telegram_component-ui-plugins-list-reply_hint')
    # The user can reply to a message with this meta to add a plugin.
    menu.metas.add(PluginsListMeta(session_id=ctx.session.session_id if ctx.session else None))

    # A duplicate can stay after the original plugin is deleted.
    for package in dict.fromkeys((*manager.plugins, *duplicates)):
        if package in manager.plugins:
            menu.main_keyboard.append(_plugin_button(manager, manager.plugins[package]))
        for index, duplicate in enumerate(duplicates.get(package, ())):
            menu.main_keyboard.append(_plugin_button(manager, duplicate, index))

    menu.footer_keyboard.append(
        KeyboardBlockSpec.callback_button(
            block_id='app-telegram_component-ui-plugins-open_repositories_list',
            text=translator.translate('app-telegram_component-ui-plugins-repositories_list-open'),
            callback_data=OpenMenuCallback(
                menu_id=PluginsMenuIDs.repositories_list_menu,
                context={},
            ),
            style='success',
        ),
    )
    return MenuBuildingSpec(menu=menu, finalizer=StripAndNavigationFinalizer())


@plugins_ui_registry.add_menu_builder(
    menu_id=PluginsMenuIDs.plugin_menu,
    context_type=PluginMenuContext,
)
async def build_plugin_menu(
    ctx: MenuBuildContext[PluginMenuContext],
    app: App,
    translator: Translator,
) -> MenuBuildingSpec:
    tr = translator.translate
    manager = app.plugins_manager
    package = ctx.context.package_name
    original = manager.plugins.get(package)
    duplicates = manager.duplicates.get(package, ())
    copies = (*duplicates, original) if original is not None else duplicates
    plugin = next((i for i in copies if str(i.path) == ctx.context.path), None)

    menu = MenuSpec()
    if plugin is None:
        menu.header_text = f'<h2>🧩 {tr("app-telegram_component-ui-plugins-plugin-title")}</h2>'
        menu.body_text = f'<p>{tr("app-telegram_component-ui-plugins-plugin-not_found")}</p>'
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

    error = plugin.error if isinstance(plugin, FailedPlugin) else None
    rows = [('version', escape(str(manifest.version)))]
    if isinstance(plugin, VerifiedPlugin):
        source = 'official' if plugin.trusted else 'unofficial'
        rows.append(('source', tr(f'app-telegram_component-ui-plugins-plugin-{source}')))
    rows.append(('folder', f'<code>{escape(str(plugin.path.absolute()))}</code>'))

    menu.header_text = f'<h2>🧩 {escape(manifest.name)}</h2>'
    menu.body_text = (
        f'{_description(manifest, translator)}'
        f'{tr(f"app-telegram_component-ui-plugins-status-{status}")}'
    )
    if isinstance(plugin, FailedPlugin) and plugin is original and disabled:
        menu.body_text += tr('app-telegram_component-ui-plugins-status-also_disabled')
    menu.body_text += (
        f'<table bordered compact>{_table_rows(rows, translator)}</table>'
        f'{_details(manifest, translator, error)}'
    )

    # The manager enables and disables the original plugin, not its copies.
    if plugin is original:
        menu.main_keyboard.append(
            KeyboardBlockSpec.callback_button(
                block_id='app-telegram_component-ui-plugins-set_plugin_enabled',
                text=tr(
                    'app-telegram_component-ui-plugins-plugin-enable'
                    if disabled
                    else 'app-telegram_component-ui-plugins-plugin-disable',
                ),
                callback_data=cbs.TogglePluginCallback(package_name=package, enabled=disabled),
                style='success' if disabled else None,
            ),
        )
    menu.main_keyboard.append(
        KeyboardBlockSpec.prerendered_block(
            block_id='app-telegram_component-ui-plugins-delete_plugin',
            block=confirmable_button(
                id='app-telegram_component-ui-plugins-delete_plugin',
                ctx=ctx.context,
                text=tr('app-telegram_component-ui-plugins-plugin-delete'),
                callback_data=cbs.DeletePluginCallback(path=ctx.context.path),
                style='danger',
            ),
        ),
    )
    return MenuBuildingSpec(menu=menu, finalizer=StripAndNavigationFinalizer())


@plugins_ui_registry.add_menu_builder(
    menu_id=PluginsMenuIDs.confirm_installation_menu,
    context_type=ConfirmInstallationMenuContext,
)
async def build_confirm_installation_menu(
    ctx: MenuBuildContext[ConfirmInstallationMenuContext],
    translator: Translator,
) -> MenuSpec:
    tr = translator.translate
    overwrite = ctx.context.installed_version is not None
    kind = 'overwrite' if ctx.context.trusted else 'warning'

    menu = MenuSpec()
    menu.header_text = f'<h2>{tr(f"app-telegram_component-ui-plugins-{kind}-title")}</h2>'
    menu.body_text = (
        f'<p>{tr("app-telegram_component-ui-plugins-plugin-title")}: '
        f'<b>{escape(ctx.context.plugin_name)}</b></p>'
    )
    if ctx.context.installed_version is not None:
        menu.body_text += (
            f'<p>{tr("app-telegram_component-ui-plugins-overwrite-installed_version")}: '
            f'<b>{escape(ctx.context.installed_version)}</b><br/>'
            f'{tr("app-telegram_component-ui-plugins-overwrite-new_version")}: '
            f'<b>{escape(ctx.context.version)}</b></p>'
            f'{tr("app-telegram_component-ui-plugins-overwrite-description")}'
        )
    if not ctx.context.trusted:
        menu.body_text += tr('app-telegram_component-ui-plugins-warning-description')

    menu.footer_keyboard.append(
        KeyboardBlockSpec.prerendered_block(
            block_id='app-telegram_component-ui-plugins-confirm_installation_actions',
            block=[
                Button(
                    button_id='app-telegram_component-ui-plugins-confirm_installation_actions-install',
                    text=tr(f'app-telegram_component-ui-plugins-{kind}-install'),
                    callback_data=cbs.InstallPreparedPluginCallback(
                        path=ctx.context.path,
                        return_session_id=ctx.context.return_session_id,
                        overwrite=overwrite,
                    ),
                    style='danger',
                ),
                Button(
                    button_id='app-telegram_component-ui-plugins-confirm_installation_actions-cancel',
                    text=i('app-telegram_component-ui-basic-widgets-cancel', 'Отмена'),
                    callback_data=cbs.DiscardPreparedPluginCallback(
                        path=ctx.context.path,
                        return_session_id=ctx.context.return_session_id,
                    ),
                ),
            ],
        ),
    )
    return menu


@plugins_ui_registry.add_menu_builder(
    menu_id=PluginsMenuIDs.repositories_list_menu,
    context_type=MenuContext,
)
async def build_repositories_list_menu(
    ctx: MenuBuildContext[MenuContext],
    app: App,
    translator: Translator,
) -> MenuBuildingSpec:
    repositories = app.plugins_manager.repositories_manager.repositories
    text_id = 'description' if repositories else 'empty'

    menu = MenuSpec()
    title = translator.translate('app-telegram_component-ui-plugins-repositories_list-title')
    menu.header_text = f'<h2>{title}</h2>'
    text = translator.translate(f'app-telegram_component-ui-plugins-repositories_list-{text_id}')
    menu.body_text = f'<p>{text}</p>'
    for id, repository in repositories.items():
        menu.main_keyboard.append(
            KeyboardBlockSpec.callback_button(
                block_id=f'app-telegram_component-ui-plugins-open_repository-{id}',
                text=escape(repository.name),
                callback_data=cbs.OpenRepositoryCallback(repository_id=id),
            ),
        )
    return MenuBuildingSpec(menu=menu, finalizer=StripAndNavigationFinalizer())


@plugins_ui_registry.add_menu_builder(
    menu_id=PluginsMenuIDs.repository_menu,
    context_type=RepositoryMenuContext,
)
async def build_repository_menu(
    ctx: MenuBuildContext[RepositoryMenuContext],
    app: App,
    translator: Translator,
) -> MenuBuildingSpec:
    manager = app.plugins_manager
    repository_id = ctx.context.repository_id
    repository = manager.repositories_manager.repositories.get(repository_id)
    name = repository.name if repository is not None else repository_id
    text_id = 'description' if ctx.context.plugins else 'empty'

    menu = MenuSpec()
    menu.header_text = f'<h2>🗂 {escape(name)}</h2>'
    text = translator.translate(f'app-telegram_component-ui-plugins-repository_page-{text_id}')
    menu.body_text = f'<p>{text}</p>'
    for package, plugin_name in ctx.context.plugins.items():
        installed = package in manager.plugins or package in manager.duplicates
        menu.main_keyboard.append(
            KeyboardBlockSpec.callback_button(
                block_id=f'app-telegram_component-ui-plugins-open_repository_plugin-{package}',
                text=f'{"🔽 " if installed else ""}{escape(plugin_name)}',
                callback_data=cbs.OpenRepositoryPluginCallback(
                    repository_id=repository_id,
                    package_name=package,
                ),
            ),
        )
    return MenuBuildingSpec(menu=menu, finalizer=StripAndNavigationFinalizer())


@plugins_ui_registry.add_menu_builder(
    menu_id=PluginsMenuIDs.repository_plugin_menu,
    context_type=RepositoryPluginMenuContext,
)
async def build_repository_plugin_menu(
    ctx: MenuBuildContext[RepositoryPluginMenuContext],
    translator: Translator,
) -> MenuBuildingSpec:
    manifest = ctx.context.manifest
    rows = [('last_version', escape(str(manifest.version)))]
    text_id = 'choose_version' if ctx.context.versions else 'no_versions'

    menu = MenuSpec()
    menu.header_text = f'<h2>🧩 {escape(manifest.name)}</h2>'
    menu.body_text = (
        f'{_description(manifest, translator)}'
        f'<table bordered compact>{_table_rows(rows, translator)}</table>'
        f'{_details(manifest, translator)}'
        f'<p>{translator.translate(f"app-telegram_component-ui-plugins-repository_page-{text_id}")}</p>'
    )
    for version in ctx.context.versions:
        menu.main_keyboard.append(
            KeyboardBlockSpec.callback_button(
                block_id=f'app-telegram_component-ui-plugins-install_release-{version}',
                text=f'📥 {escape(version)}',
                callback_data=cbs.InstallReleaseCallback(
                    repository_id=ctx.context.repository_id,
                    package_name=manifest.package,
                    version=version,
                ),
            ),
        )
    return MenuBuildingSpec(menu=menu, finalizer=StripAndNavigationFinalizer())
