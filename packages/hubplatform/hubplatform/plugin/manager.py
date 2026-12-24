from __future__ import annotations


__all__ = ['PluginManager', 'PluginManagerState']

import sys
import ntpath
import shutil
import secrets
import threading
from typing import Any, Final, Literal
from enum import Enum, auto
from types import MappingProxyType
from pathlib import Path
from tempfile import TemporaryDirectory
from collections.abc import Mapping, Iterable, Sequence

from packaging.utils import canonicalize_name

from hubplatform.logging.loggers import plugin as plugin_loggers
from hubplatform.updates.releases import replace_with_retry
lazy from hubplatform.app import HubPlatformApp

from .utils import run_in_thread
from .loader import PluginLoader
from .plugin import Plugin
from .source import PluginSource
from .stages import FailedPlugin, VerifiedPlugin, DiscoveredPlugin, IdentifiedPlugin
from .manifest import MANIFEST_NAME, PluginManifest
from .verifier import PYCACHE
from .exceptions import (
    PluginError,
    PluginSetupError,
    DuplicatePluginsError,
    PluginRepositoryError,
    PluginDependenciesError,
    PluginInstallationError,
    PluginNameReservedError,
    PluginVerificationError,
    PluginIdentificationError,
    PluginAlreadyInstalledError,
    OfficialPluginInstalledError,
)
from .repository import PluginRepository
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


class PluginManager:
    """Installs and loads plugins, runs their setup stages.

    :param app: App that the plugins get.
    :param path: Folder with plugins.
    :param loader: Plugin loader.
    :param dependencies_installer: Installer for the dependencies of the plugins.
        If ``None``, the manager uses uv and puts the packages next to the app's venv.
    :param official_repository: Repository with official plugins only. Unofficial plugins
        cannot use its package names. The manager searches it first.
    :param repositories: Other repositories, in search order.
    :param disabled_plugins: Package names of the plugins that the manager must not load.
    :param safe_mode: Find and check plugins, but do not run their code.
    :raises RuntimeError: If ``dependencies_installer`` is ``None`` and the app does
        not run in a venv.
    """

    def __init__(
        self,
        app: HubPlatformApp,
        path: str | Path,
        loader: PluginLoader,
        dependencies_installer: PluginDependenciesInstaller | None = None,
        *,
        official_repository: PluginRepository | None = None,
        repositories: Iterable[PluginRepository] = (),
        disabled_plugins: Iterable[str] = (),
        safe_mode: bool = False,
    ) -> None:
        self._app = app
        self._path = Path(path)
        self._loader = loader
        if dependencies_installer is None:
            if sys.prefix == sys.base_prefix:
                raise RuntimeError("The app doesn't run in a venv. Pass `dependencies_installer`.")
            release = Path(sys.prefix).parent
            dependencies_installer = UvPluginDependenciesInstaller(release, release / _CONSTRAINTS)
        self._dependencies_installer = dependencies_installer
        self._official_repository = official_repository
        self._repositories = tuple(repositories)
        if official_repository is not None:
            self._repositories = (official_repository, *self._repositories)
        self._safe_mode = safe_mode
        self._state = PluginManagerState.INITIAL
        self._install_lock = threading.Lock()

        self._disabled_names = {canonicalize_name(i) for i in disabled_plugins}
        self._discovered_plugins: list[DiscoveredPlugin] = []
        self._identified_plugins: dict[str, IdentifiedPlugin] = {}
        self._disabled_plugins: dict[str, IdentifiedPlugin] = {}
        self._verified_plugins: dict[str, VerifiedPlugin] = {}
        self._failed_plugins: dict[str, FailedPlugin] = {}
        self._instantiated_plugins: dict[str, Plugin] = {}

    @property
    def state(self) -> PluginManagerState:
        """Current manager state."""
        return self._state

    @property
    def safe_mode(self) -> bool:
        """``True`` if the manager does not run plugin code."""
        return self._safe_mode

    @property
    def repositories(self) -> Sequence[PluginRepository]:
        """All repositories in search order. The official one is the first."""
        return self._repositories

    @property
    def discovered_plugins(self) -> Sequence[DiscoveredPlugin]:
        """All plugin folders that the manager found."""
        return tuple(self._discovered_plugins)

    @property
    def identified_plugins(self) -> Mapping[str, IdentifiedPlugin]:
        """Enabled plugins that the app can load."""
        return MappingProxyType(self._identified_plugins)

    @property
    def disabled_plugins(self) -> Mapping[str, IdentifiedPlugin]:
        """Plugins that the user disabled."""
        return MappingProxyType(self._disabled_plugins)

    @property
    def verified_plugins(self) -> Mapping[str, VerifiedPlugin]:
        """Checked plugins from the plugins folder.

        After an update, a running plugin can have another version.
        See :attr:`instantiated_plugins`.
        """
        return MappingProxyType(self._verified_plugins)

    @property
    def failed_plugins(self) -> Mapping[str, FailedPlugin]:
        """Plugins that the manager rejected before their code ran.

        The key is the package name. It is the plugin path if the manifest is not valid
        or if the plugin has several copies.
        """
        return MappingProxyType(self._failed_plugins)

    @property
    def instantiated_plugins(self) -> Mapping[str, Plugin]:
        """Running plugins."""
        return MappingProxyType(self._instantiated_plugins)

    async def load(self) -> None:
        """Find, check and instantiate plugins.

        This method deletes the bytecode cache of signed plugins before the check.

        In safe mode, this method does not install dependencies and does not
        instantiate plugins. Copies of the same plugin do not raise an error there.

        :raises DuplicatePluginsError: If an enabled plugin has several copies. No plugin
            code ran. The app must restart in safe mode.
        :raises PluginDependenciesError: If the dependencies are not installed.
            No plugin code ran, so the app can continue without plugins.
        :raises PluginInstantiationError: If a plugin fails. The app must restart
            in safe mode.
        """
        self._check_state(PluginManagerState.INITIAL)

        for i in self._loader.discover(self._path):
            self._add_plugin(i.path)

        if not self._safe_mode:
            duplicates: dict[str, Sequence[Path]] = {}
            for failed in self._failed_plugins.values():
                if isinstance(failed.error, DuplicatePluginsError):
                    duplicates.update(failed.error.duplicates)
            if duplicates:
                self._state = PluginManagerState.FAILED
                raise DuplicatePluginsError(duplicates)

            plugins = tuple(self._verified_plugins.values())
            try:
                await self._dependencies_installer.install(plugins)
            except PluginDependenciesError:
                self._state = PluginManagerState.LOADED
                raise

            try:
                for plugin in plugins:
                    name = plugin.manifest.package
                    # `install` can replace a plugin while the dependencies are being installed.
                    if self._verified_plugins.get(name) is plugin:
                        self._instantiated_plugins[name] = self._loader.instantiate(
                            plugin, self._app
                        )
            except BaseException:
                self._state = PluginManagerState.FAILED
                raise

        self._state = PluginManagerState.LOADED

    async def pre_setup(self) -> None:
        """Run ``pre_setup`` of every plugin.

        Call this method before the setup of the app components.

        :raises PluginSetupError: If a plugin fails. The app must restart in safe mode.
        """
        self._check_state(PluginManagerState.LOADED)
        await self._run_stage('pre_setup')
        self._state = PluginManagerState.PRE_SETUP_DONE

    async def post_setup(self) -> None:
        """Run ``post_setup`` of every plugin.

        Call this method after the setup of the app components.

        :raises PluginSetupError: If a plugin fails. The app must restart in safe mode.
        """
        self._check_state(PluginManagerState.PRE_SETUP_DONE)
        await self._run_stage('post_setup')
        self._state = PluginManagerState.READY

    async def find_repository(self, package: str) -> PluginRepository | None:
        """Find the repository to install the package from.

        If several repositories have the package, only the first one counts,
        even if another one has a newer version.

        :param package: Package name.
        :return: Repository, or ``None`` if no repository has the package.
        :raises PluginRepositoryError: If it is not possible to read a repository.
            The manager does not skip it, because it can have the package.
        """
        package = canonicalize_name(package)
        for i in self._repositories:
            if package in await i.get_packages():
                return i
        return None

    async def install(self, source: PluginSource, *, overwrite: bool = False) -> VerifiedPlugin:
        """Check a plugin and put it into the plugins folder.

        This method does not run plugin code and does not install dependencies.
        If it fails, the installed plugins do not change.

        The lists of plugins get the new plugin immediately, but it starts only after
        a restart. If you overwrite a running plugin, restart the app immediately,
        because the old version can still import new files.

        :param source: Source of the plugin files.
        :param overwrite: Replace the plugin if its package is already installed.
            An unofficial plugin never replaces an official one.
        :return: Installed plugin.
        :raises PluginNameReservedError: If the plugin is not official, but the official
            repository has a package with the same name. If it is not possible to read
            the repository, the manager only logs a warning.
        :raises OfficialPluginInstalledError: If the plugin is not official, but the
            installed plugin with the same package is.
        :raises PluginAlreadyInstalledError: If the package is already installed
            and ``overwrite`` is ``False``.
        :raises PluginFetchError: If it is not possible to get the plugin files.
        :raises PluginInstallationError: If the installation fails.
        """
        plugins_path = self._path.resolve()
        try:
            plugins_path.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(None, _TEMP_PREFIX, plugins_path, True) as temp:
                # The loader does not look into subfolders, so it cannot find an unfinished plugin.
                files = Path(temp) / 'files'
                files.mkdir()
                await source.fetch(files)
                plugin = await run_in_thread(self._check, files)
                package = plugin.manifest.package
                if self._official_repository is not None and not plugin.official:
                    try:
                        if package in await self._official_repository.get_packages():
                            raise PluginNameReservedError(package)
                    except PluginRepositoryError as e:
                        logger.warning(
                            'Unable to check if %s is the name of an official plugin. %s',
                            package,
                            e,
                        )
                plugin = await run_in_thread(self._install, plugin, overwrite)
        except PluginInstallationError:
            raise
        except Exception as e:
            raise PluginInstallationError(f'Unable to install the plugin: {e}') from e

        self._add_plugin(plugin.path)

        logger.info(
            'Plugin %s %s installed into %s.',
            plugin.manifest.package,
            plugin.manifest.version,
            plugin.path,
        )
        return plugin

    def _identify(self, path: Path) -> IdentifiedPlugin:
        """Identify the plugin and check that it supports the app version.

        :raises PluginIdentificationError: See :meth:`PluginLoader.identify`. Also if the
            plugin does not support the app version.
        """
        plugin = self._loader.identify(path)
        manifest = plugin.manifest
        if not manifest.supports_app(self._app.version):
            raise PluginIdentificationError(
                plugin,
                msg=f'Plugin {manifest.package} {manifest.version} requires app version '
                f'{manifest.app_version}, but current version is {self._app.version}.',
            )
        return plugin

    def _check(self, root: Path) -> VerifiedPlugin:
        """Check the manifest and the signature of the fetched plugin."""
        try:
            identified = self._identify(root)
        except PluginIdentificationError as e:
            raise PluginInstallationError(str(e)) from e

        try:
            official = self._loader.verifier.verify(identified)
        except PluginVerificationError as e:
            raise PluginInstallationError(
                f'Plugin {identified.manifest.package} did not pass the signature check: {e}'
            ) from e
        return VerifiedPlugin(path=root, manifest=identified.manifest, official=official)

    def _install(self, plugin: VerifiedPlugin, overwrite: bool) -> VerifiedPlugin:
        """Move the checked plugin to the plugins folder."""
        manifest = plugin.manifest
        # An invalid name can lead outside of the plugins folder.
        name: str = canonicalize_name(manifest.package, validate=True)
        if ntpath.isreserved(name):
            name = f'plugin_{name}'

        plugins_path = self._path.resolve()
        target = plugins_path / name
        with self._install_lock:
            # The same package can be in several folders.
            installed: list[IdentifiedPlugin] = []
            for found in self._loader.discover(plugins_path):
                try:
                    installed_manifest = PluginManifest.from_pyproject(found.path / MANIFEST_NAME)
                except Exception:
                    logger.debug('Unable to read the manifest of %s.', found.path, exc_info=True)
                    continue
                if installed_manifest.package == manifest.package:
                    installed.append(
                        IdentifiedPlugin(path=found.path, manifest=installed_manifest)
                    )

            if not plugin.official:
                for i in installed:
                    # A damaged official plugin is still official.
                    if self._loader.verifier.is_signed(i):
                        raise OfficialPluginInstalledError(i)
            if installed and not overwrite:
                raise PluginAlreadyInstalledError(installed[0])
            if target.exists() and not any(target.samefile(i.path) for i in installed):
                raise PluginInstallationError(f'Folder {target} is already in use.')

            backup = plugins_path / f'{_BACKUP_PREFIX}{secrets.token_hex(8)}'
            moved: list[tuple[Path, Path]] = []
            try:
                for i in installed:
                    backup.mkdir(exist_ok=True)
                    old = backup / i.path.name
                    replace_with_retry(i.path, old)
                    moved.append((i.path, old))
                replace_with_retry(plugin.path, target)
            except BaseException:
                for path, old in moved:
                    try:
                        replace_with_retry(old, path)
                    except OSError:
                        logger.error(
                            'Unable to restore %s, its files are in %s.', path, old, exc_info=True
                        )
                if backup.is_dir() and not any(backup.iterdir()):
                    backup.rmdir()
                raise
            shutil.rmtree(backup, ignore_errors=True)

        return VerifiedPlugin(path=target, manifest=manifest, official=plugin.official)

    def _add_plugin(self, path: Path) -> None:
        """Check the plugin and add it to the lists that fit.

        This method does not run plugin code and does not change running plugins.
        It also removes the old entries of this folder and of deleted folders.
        It deletes the bytecode cache of a signed plugin before the check.
        """
        self._discovered_plugins = [
            i for i in self._discovered_plugins if i.path != path and i.path.exists()
        ]
        lists: tuple[dict[str, Any], ...] = (
            self._identified_plugins,
            self._disabled_plugins,
            self._verified_plugins,
            self._failed_plugins,
        )
        for plugins in lists:
            for name, i in list(plugins.items()):
                if i.path == path or not i.path.exists():
                    del plugins[name]

        self._discovered_plugins.append(DiscoveredPlugin(path=path))
        error: PluginError | None = None
        try:
            plugin = self._identify(path)
        except PluginIdentificationError as e:
            if not isinstance(e.plugin, IdentifiedPlugin):
                plugin_loggers.loader.warning('Unable to load plugin %s.', path, exc_info=True)
                self._failed_plugins[str(path)] = FailedPlugin(path=path, manifest=None, error=e)
                return
            plugin = e.plugin
            error = e

        name = plugin.manifest.package
        if name in self._disabled_names:
            self._disabled_plugins[name] = plugin
            return

        known: tuple[IdentifiedPlugin | FailedPlugin, ...] = (
            *self._identified_plugins.values(),
            *self._failed_plugins.values(),
        )
        copies = {i.path: i.manifest for i in known if i.manifest and i.manifest.package == name}
        if copies:
            # It is not clear which copy is the right one, so the manager rejects all of them.
            copies[path] = plugin.manifest
            error = DuplicatePluginsError({name: sorted(copies)})
            plugin_loggers.loader.warning('Unable to load plugin %s. %s', name, error)
            for plugins in lists:
                plugins.pop(name, None)
            for copy, manifest in copies.items():
                self._failed_plugins[str(copy)] = FailedPlugin(
                    path=copy, manifest=manifest, error=error
                )
            return

        if error is None:
            self._identified_plugins[name] = plugin
            try:
                if self._loader.verifier.is_signed(plugin):
                    # `walk` does not follow links, `rmtree` raises an error for a link.
                    for folder, subfolders, _ in plugin.path.walk():
                        if PYCACHE in subfolders:
                            subfolders.remove(PYCACHE)
                            shutil.rmtree(folder / PYCACHE)
                self._verified_plugins[name] = VerifiedPlugin(
                    path=path,
                    manifest=plugin.manifest,
                    official=self._loader.verifier.verify(plugin),
                )
                return
            except PluginVerificationError as e:
                error = e
            except OSError as e:
                error = PluginVerificationError(
                    plugin, msg=f'Unable to delete the bytecode cache of plugin {path}: {e}'
                )
                error.__cause__ = e

        plugin_loggers.loader.warning('Unable to load plugin %s.', path, exc_info=error)
        self._failed_plugins[name] = FailedPlugin(path=path, manifest=plugin.manifest, error=error)

    async def _run_stage(self, stage: Literal['pre_setup', 'post_setup']) -> None:
        for name, plugin in self._instantiated_plugins.items():
            try:
                if stage == 'pre_setup':
                    await plugin.pre_setup()
                else:
                    await plugin.post_setup()
            except BaseException as e:
                self._state = PluginManagerState.FAILED
                if not isinstance(e, Exception):
                    raise
                raise PluginSetupError(self._verified_plugins[name], stage) from e

    def _check_state(self, state: PluginManagerState) -> None:
        if self._state is not state:
            raise RuntimeError(
                f'This operation requires plugin manager state {state}, '
                f'but current state is {self._state}.'
            )
