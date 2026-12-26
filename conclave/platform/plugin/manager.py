from __future__ import annotations


__all__ = ['PluginsManager', 'PluginManagerState']

import sys
import shutil
import asyncio
import secrets
from typing import Final
from enum import Enum, auto
from types import MappingProxyType
from pathlib import Path
from tempfile import mkdtemp
from collections import defaultdict
from collections.abc import Mapping, Sequence

from packaging.utils import canonicalize_name, is_normalized_name

from conclave.platform.i18n import I18nString
from conclave.platform.logging.loggers import plugin as plugin_loggers
from conclave.platform.updates.releases import replace_with_retry
lazy from conclave.platform.app import HubPlatformApp

from .utils import run_in_thread
from .loader import PluginLoader
from .plugin import Plugin
from .source import PluginSource
from .stages import (
    FailedPlugin,
    VerifiedPlugin,
    IdentifiedPlugin,
)
from .exceptions import (
    PluginSetupError,
    DuplicatePluginsError,
    PluginDependenciesError,
    PluginInstallationError,
    PluginNotInstalledError,
    DisabledPluginsFileError,
    PluginInstantiationError,
    PluginIdentificationError,
    PluginAlreadyInstalledError,
    PreparedPluginNotFoundError,
)
from .repository import PluginRepositoriesManager
from .dependencies import PluginDependenciesInstaller, UvPluginDependenciesInstaller


logger: Final = plugin_loggers.installer

_TEMP_PREFIX: Final = '.tmp-'
_BACKUP_PREFIX: Final = '.old-'
_CONSTRAINTS: Final = 'constraints.txt'


class PluginManagerState(Enum):
    INITIAL = auto()
    LOADED = auto()
    PRE_SETUP_DONE = auto()
    READY = auto()
    FAILED = auto()


class PluginsManager:
    """Loads, installs and disables plugins.

    :param app: App that the plugins get.
    :param plugins_dir: Folder with plugins.
    :param loader: Plugin loader.
    :param disabled_plugins_path: Text file with disabled plugins, one package name per line.
        If it does not exist, no plugins are disabled.
    :param dependencies_installer: Installer for the dependencies of the plugins.
        If ``None``, the manager uses uv and puts the packages next to the app's venv.
    :param safe_mode: Find and check plugins, but do not run their code.
    :raises RuntimeError: If ``dependencies_installer`` is ``None`` and the app does
        not run in a venv.
    """

    def __init__(
        self,
        *,
        app: HubPlatformApp,
        plugins_dir: Path | str = Path('plugins'),
        loader: PluginLoader | None = None,
        disabled_plugins_path: Path | str = Path('plugins/disabled'),
        dependencies_installer: PluginDependenciesInstaller | None = None,
        safe_mode: bool = False,
        repositories_manager: PluginRepositoriesManager | None = None,
    ) -> None:
        self._app = app
        self._plugins_dir = Path(plugins_dir)
        self._loader = loader if loader is not None else PluginLoader(trusted_keys=())
        self._disabled_plugins_path = Path(disabled_plugins_path)
        if dependencies_installer is None:
            if sys.prefix == sys.base_prefix:
                raise RuntimeError("The app doesn't run in a venv. Pass `dependencies_installer`.")
            release = Path(sys.prefix).parent
            dependencies_installer = UvPluginDependenciesInstaller(release, release / _CONSTRAINTS)

        self._dependencies_installer = dependencies_installer
        self._safe_mode = safe_mode

        self._plugins: dict[str, VerifiedPlugin | FailedPlugin] = {}
        self._instantiated_plugins: dict[str, Plugin] = {}
        self._duplicates: dict[str, list[FailedPlugin]] = defaultdict(list)
        self._disabled_plugins: set[str] = set()
        self._dependencies_error: PluginDependenciesError | None = None
        self._repositories_manager = (
            repositories_manager
            if repositories_manager is not None
            else PluginRepositoriesManager()
        )

        self._lock = asyncio.Lock()
        self._state = PluginManagerState.INITIAL

    async def load(self) -> None:
        """Check all plugins and start the enabled ones.

        A rejected plugin or a duplicate does not stop the other plugins.
        In safe mode, this method does not start plugins.
        This method also deletes prepared plugins that stayed after the last run.

        :raises DisabledPluginsFileError: If it is not possible to read the file with
            disabled plugins. No plugin code ran. In safe mode, the manager only logs it.
        :raises PluginDependenciesError: If the dependencies are not installed.
            No plugin code ran, so the app can continue without plugins.
        :raises PluginInstantiationError: If a plugin fails. The app must restart
            in safe mode.
        """
        async with self._lock:
            self._check_state(PluginManagerState.INITIAL)
            logger.info(
                I18nString('platform-plugins-logs-loading', 'Loading plugins from %s...'),
                self._plugins_dir,
            )

            for folder in self._plugins_dir.glob(f'{_TEMP_PREFIX}*'):
                logger.debug(
                    I18nString(
                        'platform-plugins-logs-removing_prepared',
                        'Removing old prepared plugin %s.',
                    ),
                    folder,
                )
                shutil.rmtree(folder, ignore_errors=True)

            try:
                self._disabled_plugins = self._read_disabled_plugins()
            except DisabledPluginsFileError:
                if not self._safe_mode:
                    raise
                logger.warning(
                    I18nString(
                        'platform-plugins-logs-unable_to_read_disabled',
                        'Unable to read disabled plugins.',
                    ),
                    exc_info=True,
                )

            for i in self._loader.discover(self._plugins_dir):
                try:
                    plugin = self._loader.identify(path=i.path)
                except Exception as e:
                    logger.warning(
                        I18nString(
                            'platform-plugins-logs-unable_to_identify',
                            'Failed to identify plugin at %s: %s. Skipping.',
                        ),
                        i.path,
                        str(e),
                        exc_info=True,
                    )
                    continue

                package_name = plugin.manifest.package
                if package_name in self._plugins:
                    err = DuplicatePluginsError(self._plugins[package_name], plugin)
                    self._duplicates[package_name].append(FailedPlugin.from_plugin(plugin, err))
                    logger.warning(
                        I18nString(
                            'platform-plugins-logs-duplicate',
                            'Duplicate plugin %s at %s. Skipping.',
                        ),
                        package_name,
                        plugin.path,
                    )
                    continue

                try:
                    self._plugins[plugin.manifest.package] = self._verify(plugin)
                except Exception as e:
                    self._plugins[plugin.manifest.package] = FailedPlugin.from_plugin(plugin, e)
                    logger.warning(
                        I18nString(
                            'platform-plugins-logs-unable_to_verify',
                            'Failed to verify plugin %s at %s: %s.',
                        ),
                        package_name,
                        plugin.path,
                        str(e),
                        exc_info=True,
                    )

            if self._safe_mode:
                self._state = PluginManagerState.LOADED
                logger.info(
                    I18nString(
                        'platform-plugins-logs-safe_mode',
                        'Safe mode: plugins are not started. Plugins found: %d.',
                    ),
                    len(self._plugins),
                )
                return

            # Python executes compiled cache if it exists, but verifier doesn't check it,
            # so we need make python ignore it.
            sys.pycache_prefix = mkdtemp()
            sys.dont_write_bytecode = True

            enabled = {
                k: v
                for k, v in self._plugins.items()
                if not isinstance(v, FailedPlugin) and k not in self._disabled_plugins
            }
            for name in sorted(self._plugins.keys() & self._disabled_plugins):
                logger.info(
                    I18nString(
                        'platform-plugins-logs-disabled',
                        'Plugin %s is disabled. Skipping.',
                    ),
                    name,
                )

            try:
                await self._dependencies_installer.install(enabled.values())
            except PluginDependenciesError as e:
                self._dependencies_error = e
                self._state = PluginManagerState.LOADED
                raise
            except BaseException:
                self._state = PluginManagerState.FAILED
                raise

            for name, pl in enabled.items():
                try:
                    self._instantiated_plugins[name] = self._loader.instantiate(pl, self._app)
                except PluginInstantiationError:
                    self._state = PluginManagerState.FAILED
                    raise
                logger.info(
                    I18nString('platform-plugins-logs-loaded', 'Plugin %s %s loaded.'),
                    name,
                    pl.manifest.version,
                )

            self._state = PluginManagerState.LOADED
            logger.info(
                I18nString('platform-plugins-logs-all_loaded', 'Plugins loaded: %d of %d.'),
                len(self._instantiated_plugins),
                len(self._plugins),
            )

    async def pre_setup(self) -> None:
        """Run ``pre_setup`` of every running plugin.

        Call this method before the setup of the app components.

        :raises PluginSetupError: If a plugin fails. The app must restart in safe mode.
        """
        self._check_state(PluginManagerState.LOADED)

        for name, plugin in self._instantiated_plugins.items():
            logger.debug(
                I18nString('platform-plugins-logs-running_stage', 'Running %s of plugin %s...'),
                'pre_setup',
                name,
            )
            try:
                await plugin.pre_setup()
            except Exception as e:
                self._state = PluginManagerState.FAILED
                raise PluginSetupError(self._plugins[name], 'pre_setup') from e

        self._state = PluginManagerState.PRE_SETUP_DONE

    async def post_setup(self) -> None:
        """Run ``post_setup`` of every running plugin.

        Call this method after the setup of the app components.

        :raises PluginSetupError: If a plugin fails. The app must restart in safe mode.
        """
        self._check_state(PluginManagerState.PRE_SETUP_DONE)

        for name, plugin in self._instantiated_plugins.items():
            logger.debug(
                I18nString('platform-plugins-logs-running_stage', 'Running %s of plugin %s...'),
                'post_setup',
                name,
            )
            try:
                await plugin.post_setup()
            except Exception as e:
                self._state = PluginManagerState.FAILED
                raise PluginSetupError(self._plugins[name], 'post_setup') from e

        self._state = PluginManagerState.READY

    async def prepare(self, source: PluginSource) -> VerifiedPlugin:
        """Get a plugin and check it, but do not install it.

        Call this method after :meth:`load`. Then pass the path of the result
        to :meth:`install_prepared` or :meth:`discard_prepared`.

        :param source: Source of the plugin files.
        :return: Checked plugin in a temporary folder. Its ``trusted`` is ``False``
            if it is not signed.
        :raises PluginError: If it is not possible to get the plugin or it is not valid.
        """
        self._plugins_dir.mkdir(parents=True, exist_ok=True)
        folder = self._plugins_dir / f'{_TEMP_PREFIX}{secrets.token_hex(8)}'
        folder.mkdir()
        logger.info(
            I18nString('platform-plugins-logs-preparing', 'Getting and checking a new plugin...'),
        )
        logger.debug(
            I18nString(
                'platform-plugins-logs-preparing_details',
                'Plugin source: %s. Temporary folder: %s.',
            ),
            type(source).__name__,
            folder,
        )
        try:
            await source.fetch(folder)
            plugin = await run_in_thread(self._check_new_plugin, folder)
        except BaseException:
            shutil.rmtree(folder, ignore_errors=True)
            raise
        logger.info(
            I18nString('platform-plugins-logs-prepared', 'Plugin %s %s is ready to install.'),
            plugin.manifest.package,
            plugin.manifest.version,
        )
        return plugin

    async def install_prepared(
        self,
        path: Path | str,
        *,
        overwrite: bool = False,
    ) -> VerifiedPlugin:
        """Check a prepared plugin again and put it into the plugins folder.

        The new plugin starts only after a restart. If this method fails, the installed
        plugins do not change, and the prepared plugin stays until :meth:`discard_prepared`.

        :param path: Path of the plugin from :meth:`prepare`.
        :param overwrite: Replace the plugin if it is already installed.
        :return: Installed plugin.
        :raises PreparedPluginNotFoundError: If there is no prepared plugin at this path.
        :raises PluginAlreadyInstalledError: If the plugin is already installed
            and ``overwrite`` is ``False``.
        :raises PluginError: If the plugin is not valid or its folder name is in use.
        :raises OSError: If it is not possible to move the plugin files.
        """
        async with self._lock:
            return await run_in_thread(self._install_prepared, Path(path), overwrite)

    async def discard_prepared(self, path: Path | str) -> None:
        """Delete the files of a prepared plugin.

        :param path: Path of the plugin from :meth:`prepare`.
        :raises PreparedPluginNotFoundError: If there is no prepared plugin at this path.
        """
        async with self._lock:
            path = self._find_prepared(Path(path))
            logger.debug(
                I18nString('platform-plugins-logs-discarding', 'Deleting prepared plugin at %s.'),
                path,
            )
            await run_in_thread(shutil.rmtree, path, ignore_errors=True)

    async def uninstall(self, path: Path | str) -> None:
        """Delete a plugin folder. Other copies of the plugin stay.

        Call this method after :meth:`load`. A running plugin stops only after a restart.

        :param path: Path to the plugin folder. It must be directly in the plugins folder.
        :raises PluginNotInstalledError: If there is no plugin at this path.
        :raises OSError: If it is not possible to delete the plugin files.
        """
        async with self._lock:
            self._check_state(
                PluginManagerState.LOADED,
                PluginManagerState.PRE_SETUP_DONE,
                PluginManagerState.READY,
                PluginManagerState.FAILED,
            )
            await run_in_thread(self._uninstall, Path(path))

    def disable_plugin(self, package_name: str) -> None:
        """Disable a plugin and save the file with disabled plugins.

        Call this method after :meth:`load`. A running plugin stops only after a restart.
        If the plugin is already disabled, this method does nothing.

        :param package_name: Package name of the plugin.
        :raises DisabledPluginsFileError: If it is not possible to save the file.
            The plugin stays enabled.
        """
        self._save_disabled_plugins(self._disabled_plugins | {canonicalize_name(package_name)})

    def enable_plugin(self, package_name: str) -> None:
        """Enable a plugin and save the file with disabled plugins.

        Call this method after :meth:`load`. The plugin starts only after a restart.
        If the plugin is already enabled, this method does nothing.

        :param package_name: Package name of the plugin.
        :raises DisabledPluginsFileError: If it is not possible to save the file.
            The plugin stays disabled.
        """
        self._save_disabled_plugins(self._disabled_plugins - {canonicalize_name(package_name)})

    def is_disabled(self, package_name: str) -> bool:
        """Check if the plugin is disabled.

        :param package_name: Package name of the plugin.
        """
        return canonicalize_name(package_name) in self._disabled_plugins

    def is_failed(self, package_name: str) -> bool:
        """Check if the manager rejected the plugin.

        :param package_name: Package name of the plugin.
        """
        return isinstance(self._plugins.get(canonicalize_name(package_name)), FailedPlugin)

    def is_verified(self, package_name: str) -> bool:
        """Check if the plugin passed all checks. It can still be disabled.

        :param package_name: Package name of the plugin.
        """
        return isinstance(self._plugins.get(canonicalize_name(package_name)), VerifiedPlugin)

    def _read_disabled_plugins(self) -> set[str]:
        """Return the package names from the file with disabled plugins."""
        try:
            text = self._disabled_plugins_path.read_text(encoding='utf-8-sig')
        except FileNotFoundError:
            return set()
        except (OSError, UnicodeError) as e:
            raise DisabledPluginsFileError(
                self._disabled_plugins_path,
                msg=f'Unable to read disabled plugins from {self._disabled_plugins_path}: {e}',
            ) from e
        return {canonicalize_name(i.strip()) for i in text.splitlines() if i.strip()}

    def _save_disabled_plugins(self, disabled_plugins: set[str]) -> None:
        """Save the package names to the file, then use them as the disabled plugins."""
        # Before `load()`, the manager does not know the names from the file and can lose them.
        self._check_state(
            PluginManagerState.LOADED,
            PluginManagerState.PRE_SETUP_DONE,
            PluginManagerState.READY,
            PluginManagerState.FAILED,
        )
        if disabled_plugins == self._disabled_plugins:
            return

        path = self._disabled_plugins_path
        temp = path.with_name(f'{path.name}.tmp')
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            temp.write_text(''.join(f'{i}\n' for i in sorted(disabled_plugins)), encoding='utf-8')
            replace_with_retry(temp, path)
        except OSError as e:
            raise DisabledPluginsFileError(
                path,
                msg=f'Unable to save disabled plugins to {path}: {e}',
            ) from e
        self._disabled_plugins = disabled_plugins
        logger.info(
            I18nString(
                'platform-plugins-logs-disabled_changed',
                'Disabled plugins after a restart: %s.',
            ),
            sorted(disabled_plugins),
        )

    def _check_new_plugin(self, files: Path) -> VerifiedPlugin:
        """Check the fetched plugin."""
        plugin = self._verify(self._loader.identify(files))
        package = plugin.manifest.package
        if not is_normalized_name(package):
            raise PluginInstallationError(f'Package name {package!r} is not valid.')
        return plugin

    def _find_prepared(self, path: Path) -> Path:
        """Return the path of a prepared plugin, or raise an error if there is none."""
        prepared = self._plugins_dir / path.name
        if (
            path.parent.resolve() != self._plugins_dir.resolve()
            or not path.name.startswith(_TEMP_PREFIX)
            or not prepared.is_dir()
        ):
            raise PreparedPluginNotFoundError(path)
        return prepared

    def _install_prepared(self, path: Path, overwrite: bool) -> VerifiedPlugin:
        """Check the prepared plugin and move it to the plugins folder."""
        plugin = self._check_new_plugin(self._find_prepared(path))
        package = plugin.manifest.package

        installed = self._plugins.get(package)
        if installed and not overwrite:
            raise PluginAlreadyInstalledError(installed)

        target = installed.path if installed else self._plugins_dir / package
        backup = self._plugins_dir / f'{_BACKUP_PREFIX}{secrets.token_hex(8)}'
        if installed:
            replace_with_retry(target, backup)
        elif target.exists():
            raise PluginInstallationError(f'Folder {target} is already in use.')

        try:
            replace_with_retry(plugin.path, target)
        except BaseException:
            if installed:
                replace_with_retry(backup, target)
            raise
        shutil.rmtree(backup, ignore_errors=True)

        result = VerifiedPlugin(path=target, manifest=plugin.manifest, trusted=plugin.trusted)
        self._plugins[package] = result
        if installed:
            logger.info(
                I18nString(
                    'platform-plugins-logs-replaced',
                    'Plugin %s %s replaced version %s. It starts after a restart.',
                ),
                package,
                plugin.manifest.version,
                installed.manifest.version,
            )
        else:
            logger.info(
                I18nString(
                    'platform-plugins-logs-installed',
                    'Plugin %s %s installed. It starts after a restart.',
                ),
                package,
                plugin.manifest.version,
            )
        return result

    def _uninstall(self, path: Path) -> None:
        """Delete the plugin folder and forget the plugins that no longer exist."""
        path = path.parent.resolve() / path.name
        if path not in [i.path for i in self._loader.discover(self._plugins_dir)]:
            raise PluginNotInstalledError(path)

        backup = self._plugins_dir / f'{_BACKUP_PREFIX}{secrets.token_hex(8)}'
        replace_with_retry(path, backup)
        shutil.rmtree(backup, ignore_errors=True)

        self._plugins = {k: v for k, v in self._plugins.items() if v.path.exists()}
        for package, copies in list(self._duplicates.items()):
            copies[:] = [i for i in copies if i.path.exists()]
            if not copies:
                del self._duplicates[package]
        logger.info(I18nString('platform-plugins-logs-uninstalled', 'Plugin at %s deleted.'), path)

    def _verify(self, plugin: IdentifiedPlugin) -> VerifiedPlugin:
        """Check the app version, the signature and the files of the plugin."""
        if not plugin.manifest.supports_app(self._app.version):
            raise PluginIdentificationError(
                plugin,
                msg=f'Plugin {plugin.manifest.package} {plugin.manifest.version} requires app '
                f'version {plugin.manifest.app_version}, but current version is '
                f'{self._app.version}.',
            )

        return self._loader.verifier.verify(plugin)

    def _check_state(self, *states: PluginManagerState) -> None:
        """Raise an error if the current state is not one of ``states``."""
        if self._state not in states:
            raise Exception  # todo

    @property
    def app(self) -> HubPlatformApp:
        """App that the plugins get."""
        return self._app

    @property
    def repositories_manager(self) -> PluginRepositoriesManager:
        return self._repositories_manager

    @property
    def plugins_dir(self) -> Path:
        """Folder with plugins."""
        return self._plugins_dir

    @property
    def loader(self) -> PluginLoader:
        """Plugin loader."""
        return self._loader

    @property
    def dependencies_installer(self) -> PluginDependenciesInstaller:
        """Installer for the dependencies of the plugins."""
        return self._dependencies_installer

    @property
    def safe_mode(self) -> bool:
        """``True`` if the manager does not run plugin code."""
        return self._safe_mode

    @property
    def plugins(self) -> Mapping[str, VerifiedPlugin | FailedPlugin]:
        """Installed plugins by package name, also rejected and disabled ones."""
        return MappingProxyType(self._plugins)

    @property
    def verified_plugins(self) -> Mapping[str, VerifiedPlugin]:
        """Plugins that passed all checks, by package name. They can be disabled."""
        return {k: v for k, v in self._plugins.items() if isinstance(v, VerifiedPlugin)}

    @property
    def failed_plugins(self) -> Mapping[str, FailedPlugin]:
        """Rejected plugins by package name. Duplicates are in :attr:`duplicates`."""
        return {k: v for k, v in self._plugins.items() if isinstance(v, FailedPlugin)}

    @property
    def instantiated_plugins(self) -> Mapping[str, Plugin]:
        """Running plugins by package name."""
        return MappingProxyType(self._instantiated_plugins)

    @property
    def duplicates(self) -> Mapping[str, Sequence[FailedPlugin]]:
        """Skipped copies of plugins by package name."""
        return {k: tuple(v) for k, v in self._duplicates.items()}

    @property
    def disabled_plugins(self) -> frozenset[str]:
        """Package names of disabled plugins."""
        return frozenset(self._disabled_plugins)

    @property
    def dependencies_error(self) -> PluginDependenciesError | None:
        """Error of the dependency installation, or ``None`` if it did not fail."""
        return self._dependencies_error
