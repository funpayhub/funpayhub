from __future__ import annotations


__all__ = ['PluginManager', 'PluginManagerState']

import sys
import ntpath
import shutil
import asyncio
import secrets
import threading
from typing import Final, Literal
from enum import Enum, auto
from pathlib import Path
from collections.abc import Mapping, Sequence

from hubplatform.logging.loggers import plugin as plugin_loggers
from hubplatform.updates.releases import replace_with_retry

from .info import (
    MANIFEST_NAME,
    FailedPlugin,
    PluginManifest,
    VerifiedPlugin,
    DiscoveredPlugin,
    IdentifiedPlugin,
)
from .utils import run_in_thread, is_plugin_folder_name
from .loader import PluginLoader
from .plugin import Plugin
from .installer import PluginInstaller
from .exceptions import (
    PluginSetupError,
    PluginDependenciesError,
    PluginInstallationError,
    PluginVerificationError,
    PluginAlreadyInstalledError,
    OfficialPluginInstalledError,
)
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

    :param path: Folder with plugins.
    :param loader: New plugin loader. The manager takes all lists of plugins from it.
    :param dependencies_installer: Installer for the dependencies of the plugins.
        If ``None``, the manager uses uv and puts the packages next to the app's venv.
    :param safe_mode: Find and check plugins, but do not run their code.
    :raises RuntimeError: If ``dependencies_installer`` is ``None`` and the app does
        not run in a venv.
    """

    def __init__(
        self,
        path: str | Path,
        loader: PluginLoader,
        dependencies_installer: PluginDependenciesInstaller | None = None,
        *,
        safe_mode: bool = False,
    ) -> None:
        self._path = Path(path)
        self._loader = loader
        if dependencies_installer is None:
            if sys.prefix == sys.base_prefix:
                raise RuntimeError(
                    'The app does not run in a venv. Pass `dependencies_installer`.'
                )
            release = Path(sys.prefix).parent
            dependencies_installer = UvPluginDependenciesInstaller(release, release / _CONSTRAINTS)
        self._dependencies_installer = dependencies_installer
        self._safe_mode = safe_mode
        self._state = PluginManagerState.INITIAL
        self._install_lock = threading.Lock()

    @property
    def state(self) -> PluginManagerState:
        """Current manager state."""
        return self._state

    @property
    def safe_mode(self) -> bool:
        """``True`` if the manager does not run plugin code."""
        return self._safe_mode

    @property
    def discovered_plugins(self) -> Sequence[DiscoveredPlugin]:
        """See :attr:`PluginLoader.discovered_plugins`."""
        return self._loader.discovered_plugins

    @property
    def identified_plugins(self) -> Mapping[str, IdentifiedPlugin]:
        """See :attr:`PluginLoader.identified_plugins`."""
        return self._loader.identified_plugins

    @property
    def disabled_plugins(self) -> Mapping[str, IdentifiedPlugin]:
        """See :attr:`PluginLoader.disabled_plugins`."""
        return self._loader.disabled_plugins

    @property
    def verified_plugins(self) -> Mapping[str, VerifiedPlugin]:
        """See :attr:`PluginLoader.verified_plugins`."""
        return self._loader.verified_plugins

    @property
    def failed_plugins(self) -> Mapping[str, FailedPlugin]:
        """See :attr:`PluginLoader.failed_plugins`."""
        return self._loader.failed_plugins

    @property
    def instantiated_plugins(self) -> Mapping[str, Plugin]:
        """See :attr:`PluginLoader.instantiated_plugins`."""
        return self._loader.instantiated_plugins

    async def load(self) -> None:
        """Find, check and instantiate plugins.

        In safe mode, this method does not install dependencies and does not
        instantiate plugins.

        :raises PluginDependenciesError: If the dependencies are not installed.
            No plugin code ran, so the app can continue without plugins.
        :raises PluginInstantiationError: If a plugin fails. The app must restart
            in safe mode.
        """
        self._check_state(PluginManagerState.INITIAL)

        self._loader.discover(self._path)
        self._loader.identify()
        self._loader.verify()

        if not self._safe_mode:
            try:
                await self._dependencies_installer.install(self._loader.verified_plugins.values())
            except PluginDependenciesError:
                self._state = PluginManagerState.LOADED
                raise

            try:
                self._loader.instantiate()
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

    async def install(
        self, installer: PluginInstaller, *, overwrite: bool = False
    ) -> VerifiedPlugin:
        """Check a plugin and put it into the plugins folder.

        This method does not run plugin code and does not install dependencies.
        If it fails, the installed plugins do not change.

        The app loads the plugin on the next start, and the lists of plugins do not
        change before that. If you overwrite a running plugin, restart the app
        immediately, because the plugin can still import new files.

        :param installer: Source of the plugin files.
        :param overwrite: Replace the plugin if its package is already installed.
            An unofficial plugin never replaces an official one.
        :return: Installed plugin.
        :raises OfficialPluginInstalledError: If the plugin is not official, but the
            installed plugin with the same package is.
        :raises PluginAlreadyInstalledError: If the package is already installed
            and ``overwrite`` is ``False``.
        :raises PluginInstallationError: If the installation fails.
        """
        # The loader does not look into subfolders, so it cannot find an unfinished plugin.
        temp = self._path.resolve() / f'{_TEMP_PREFIX}{secrets.token_hex(8)}'
        files = temp / 'files'
        try:
            files.mkdir(parents=True)
            root = (await installer.unpack(files)).resolve()
            if not root.is_relative_to(files):
                raise PluginInstallationError(f'Plugin folder {root} is not inside {files}.')
            plugin = await run_in_thread(self._install, root, overwrite)
        except PluginInstallationError:
            raise
        except Exception as e:
            raise PluginInstallationError(f'Unable to install the plugin: {e}') from e
        finally:
            await asyncio.to_thread(shutil.rmtree, temp, True)

        logger.info(
            'Plugin %s %s installed into %s.',
            plugin.manifest.package,
            plugin.manifest.version,
            plugin.path,
        )
        return plugin

    def _install(self, root: Path, overwrite: bool) -> VerifiedPlugin:
        """Check the unpacked plugin and move it to the plugins folder."""
        manifest = PluginManifest.from_pyproject(root / MANIFEST_NAME)
        package = manifest.entry_package
        if not package.isidentifier() or not (
            (root / package).is_dir() or (root / f'{package}.py').is_file()
        ):
            raise ValueError(f'Package {package!r} is not found next to {MANIFEST_NAME}.')

        app_version = self._loader.app.version
        if not manifest.supports_app(app_version):
            raise PluginInstallationError(
                f'Plugin {manifest.package} {manifest.version} requires app version '
                f'{manifest.app_version}, but current version is {app_version}.'
            )

        try:
            plugin = self._loader.verify_plugin(IdentifiedPlugin(path=root, manifest=manifest))
        except PluginVerificationError as e:
            raise PluginInstallationError(
                f'Plugin {manifest.package} did not pass the signature check: {e}'
            ) from e

        name = manifest.package.replace('-', '_')
        if not is_plugin_folder_name(name) or ntpath.isreserved(name):
            name = f'plugin_{name}'
        if not is_plugin_folder_name(name):
            raise ValueError(f'Invalid package name: {manifest.package!r}.')

        plugins_path = self._path.resolve()
        target = plugins_path / name
        with self._install_lock:
            # The same package can be in several folders.
            installed: list[IdentifiedPlugin] = []
            for path in plugins_path.iterdir():
                if not (path / MANIFEST_NAME).is_file():
                    continue
                try:
                    installed_manifest = PluginManifest.from_pyproject(path / MANIFEST_NAME)
                except Exception:
                    logger.debug('Unable to read the manifest of %s.', path, exc_info=True)
                    continue
                if installed_manifest.package == manifest.package:
                    installed.append(IdentifiedPlugin(path=path, manifest=installed_manifest))

            if not plugin.official:
                for i in installed:
                    # A damaged official plugin is still official.
                    if self._loader.is_signed(i):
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
                replace_with_retry(root, target)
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

    async def _run_stage(self, stage: Literal['pre_setup', 'post_setup']) -> None:
        for name, plugin in self._loader.instantiated_plugins.items():
            try:
                if stage == 'pre_setup':
                    await plugin.pre_setup()
                else:
                    await plugin.post_setup()
            except BaseException as e:
                self._state = PluginManagerState.FAILED
                if not isinstance(e, Exception):
                    raise
                raise PluginSetupError(self._loader.verified_plugins[name], stage) from e

    def _check_state(self, state: PluginManagerState) -> None:
        if self._state is not state:
            raise RuntimeError(
                f'This operation requires plugin manager state {state}, '
                f'but current state is {self._state}.'
            )
