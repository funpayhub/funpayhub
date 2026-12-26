from __future__ import annotations


__all__ = ['PluginDependenciesInstaller']

import sys
import time
import shutil
import asyncio
import hashlib
import secrets
import importlib
import sysconfig
from typing import Final
from abc import ABC, abstractmethod
from pathlib import Path
from itertools import combinations
from collections.abc import Mapping, Iterable, Sequence

from packaging.requirements import Requirement

from conclave.platform.i18n import I18nString
from conclave.platform.logging.loggers import plugin as plugin_loggers
from conclave.platform.updates.releases import replace_with_retry

from ..stages import IdentifiedPlugin
from ..exceptions import (
    DependencyConflict,
    PluginDependenciesError,
    PluginDependenciesConflictError,
)


logger: Final = plugin_loggers.dependencies

_INSTALL_TIMEOUT: Final = 4 * 60

_FOLDER_PREFIX: Final = 'plugin-deps-'
_TEMP_PREFIX: Final = f'{_FOLDER_PREFIX}tmp-'


class PluginDependenciesInstaller(ABC):
    """Installs plugin dependencies into a separate folder.

    :param path: Parent folder for the folders with plugin packages.
    :param constraints: File with the exact versions of the app's packages.
        If this file does not exist, the installer ignores these versions.
    :param timeout: Time limit for one :meth:`install` call, in seconds.
    """

    def __init__(
        self,
        path: str | Path,
        constraints: str | Path,
        timeout: float = _INSTALL_TIMEOUT,
    ) -> None:
        self._path = Path(path).resolve()
        self._constraints = Path(constraints)
        self._timeout = timeout

    async def install(self, plugins: Iterable[IdentifiedPlugin], *, rebuild: bool = False) -> None:
        """Make the dependencies of the plugins available for import.

        This method does not run plugin code and does not change the app's packages.

        :param plugins: Plugins that the app is going to load.
        :param rebuild: Install the dependencies again, even if they are already installed.
        :raises PluginDependenciesError: If the installation fails.
        """
        requirements = {
            i.manifest.package: i.manifest.dependencies for i in plugins if i.manifest.dependencies
        }
        if not requirements:
            logger.debug(
                I18nString(
                    'platform-plugins-logs-no_dependencies',
                    'The plugins have no dependencies.',
                ),
            )
            return

        if not self._constraints.is_file():
            logger.warning(
                I18nString(
                    'platform-plugins-logs-no_constraints',
                    'Constraints file %s is not found, ignoring the versions of the app packages.',
                ),
                self._constraints,
            )

        try:
            folder = self._path / f'{_FOLDER_PREFIX}{self._hash(requirements)}'
            if rebuild or not folder.is_dir():
                await self._build(requirements, folder, rebuild)
            else:
                logger.debug(
                    I18nString(
                        'platform-plugins-logs-dependencies_ready',
                        'Plugin dependencies are already installed in %s.',
                    ),
                    folder,
                )
                await asyncio.to_thread(self._remove_old_folders, folder)
        except OSError as e:
            raise PluginDependenciesError(f'Unable to install plugin dependencies: {e}') from e

        if str(folder) not in sys.path:
            sys.path.append(str(folder))
        importlib.invalidate_caches()

    async def _build(
        self,
        requirements: Mapping[str, Sequence[Requirement]],
        folder: Path,
        rebuild: bool,
    ) -> None:
        """Install ``requirements`` into a temporary folder and rename it to ``folder``."""
        logger.info(
            I18nString(
                'platform-plugins-logs-installing_dependencies',
                'Installing dependencies of plugins: %s...',
            ),
            list(requirements),
        )
        # A requirement can contain a link with a password, so the log gets only names.
        logger.debug(
            I18nString('platform-plugins-logs-packages', 'Packages to install: %s.'),
            sorted({j.name for i in requirements.values() for j in i}),
        )
        self._path.mkdir(parents=True, exist_ok=True)
        temp = self._temp_folder()
        deadline = asyncio.get_running_loop().time() + self._timeout
        try:
            try:
                async with asyncio.timeout_at(deadline):
                    conflict = await self._install(
                        [j for i in requirements.values() for j in i],
                        temp,
                        no_cache=rebuild,
                    )
            except TimeoutError as e:
                raise PluginDependenciesError(
                    f'Plugin dependencies were not installed in {self._timeout} seconds.',
                ) from e

            if conflict is None:
                await asyncio.to_thread(self._publish, temp, folder, rebuild)
                logger.info(
                    I18nString(
                        'platform-plugins-logs-dependencies_installed',
                        'Plugin dependencies installed.',
                    ),
                )
                logger.debug(
                    I18nString(
                        'platform-plugins-logs-dependencies_folder',
                        'Folder with plugin dependencies: %s.',
                    ),
                    folder,
                )
                return

            logger.info(
                I18nString(
                    'platform-plugins-logs-finding_conflicts',
                    'Plugin dependencies conflict. Looking for the conflicting plugins...',
                ),
            )

            try:
                async with asyncio.timeout_at(deadline):
                    conflicts = await self._find_conflicts(requirements, temp)
            except TimeoutError, PluginDependenciesError:
                logger.warning(
                    I18nString(
                        'platform-plugins-logs-unable_to_find_conflicts',
                        'Unable to find the conflicting plugins.',
                    ),
                    exc_info=True,
                )
                conflicts = []
            if conflicts:
                logger.warning(
                    I18nString(
                        'platform-plugins-logs-conflicts',
                        'Plugins with conflicting dependencies: %s.',
                    ),
                    [' + '.join(i.plugins) for i in conflicts],
                )
            raise PluginDependenciesConflictError(conflicts, details=conflict)
        finally:
            await asyncio.to_thread(shutil.rmtree, temp, True)

    def _publish(self, temp: Path, folder: Path, rebuild: bool) -> None:
        if rebuild and folder.is_dir():
            self._remove_folder(folder)
        try:
            replace_with_retry(temp, folder)
        except OSError:
            # Another process can install the same dependencies at the same time.
            if not folder.is_dir():
                raise

    def _remove_old_folders(self, current: Path) -> None:
        for i in self._path.glob(f'{_FOLDER_PREFIX}*'):
            if i == current or i.is_symlink() or i.is_junction() or not i.is_dir():
                continue
            try:
                if not i.name.startswith(_TEMP_PREFIX):
                    logger.debug(
                        I18nString(
                            'platform-plugins-logs-removing_dependencies',
                            'Removing old plugin dependencies %s.',
                        ),
                        i,
                    )
                    self._remove_folder(i)
                # Another process can still use a new temporary folder.
                elif time.time() - i.stat().st_mtime > self._timeout:
                    shutil.rmtree(i, ignore_errors=True)
            except OSError:
                logger.warning(
                    I18nString('platform-plugins-logs-unable_to_remove', 'Unable to remove %s.'),
                    i,
                    exc_info=True,
                )

    def _remove_folder(self, folder: Path) -> None:
        # A partly removed folder must not keep its name, because the app can use it again.
        temp = self._temp_folder()
        replace_with_retry(folder, temp)
        shutil.rmtree(temp, ignore_errors=True)

    def _temp_folder(self) -> Path:
        return self._path / f'{_TEMP_PREFIX}{secrets.token_hex(8)}'

    def _hash(self, requirements: Mapping[str, Sequence[Requirement]]) -> str:
        """Return a hash of everything that the installed packages depend on."""
        constraints = 'no constraints'
        if self._constraints.is_file():
            constraints = hashlib.sha256(self._constraints.read_bytes()).hexdigest()
        parts = [
            sysconfig.get_platform(),
            # Python version and ABI
            str(sysconfig.get_config_var('EXT_SUFFIX')),
            constraints,
            *sorted({str(j) for i in requirements.values() for j in i}),
        ]
        return hashlib.sha256('\n'.join(parts).encode()).hexdigest()[:16]

    async def _find_conflicts(
        self,
        requirements: Mapping[str, Sequence[Requirement]],
        target: Path,
    ) -> list[DependencyConflict]:
        """Return the plugins that conflict with the app or with each other.

        The list is empty if only three or more plugins together cause the conflict.
        """
        conflicts = []
        compatible = []
        for name, i in requirements.items():
            if (details := await self._install(i, target, dry_run=True)) is None:
                compatible.append(name)
            else:
                conflicts.append(DependencyConflict(plugins=(name,), details=details))

        for pair in combinations(compatible, 2):
            details = await self._install(
                [j for i in pair for j in requirements[i]],
                target,
                dry_run=True,
            )
            if details is not None:
                conflicts.append(DependencyConflict(plugins=pair, details=details))
        return conflicts

    @abstractmethod
    async def _install(
        self,
        requirements: Sequence[Requirement],
        target: Path,
        *,
        dry_run: bool = False,
        no_cache: bool = False,
    ) -> str | None:
        """Install the requirements into a folder.

        :param requirements: Requirements to install.
        :param target: Folder for the packages.
        :param dry_run: Only check the requirements.
        :param no_cache: Download all packages again.
        :return: The error text if the requirements conflict, else ``None``.
        :raises PluginDependenciesError: On any other error.
        """
