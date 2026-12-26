from __future__ import annotations


__all__ = ['UvPluginDependenciesInstaller']

import sys
import asyncio
import sysconfig
from typing import Final
from pathlib import Path
from collections.abc import Sequence

from packaging.requirements import Requirement

from conclave.platform.i18n import I18nString
from conclave.platform.logging.loggers import plugin as plugin_loggers

from .base import PluginDependenciesInstaller
from ..exceptions import PluginDependenciesError


logger: Final = plugin_loggers.dependencies

_CONFLICT_CODE: Final = 1


class UvPluginDependenciesInstaller(PluginDependenciesInstaller):
    """Installs plugin dependencies with the uv from the current environment."""

    async def _install(
        self,
        requirements: Sequence[Requirement],
        target: Path,
        *,
        dry_run: bool = False,
        no_cache: bool = False,
    ) -> str | None:
        args = [
            *('pip', 'install', '--python', sys.executable, '--no-sources'),
            *('--target', str(target)),
            *('--requirements', '-'),
        ]
        if self._constraints.is_file():
            args += ['--constraints', str(self._constraints)]
        if dry_run:
            args.append('--dry-run')
        if no_cache:
            args.append('--no-cache')

        logger.debug(
            I18nString(
                'platform-plugins-logs-running_uv',
                'Running uv. Packages: %d, only check: %s.',
            ),
            len(requirements),
            dry_run,
        )
        try:
            process = await asyncio.create_subprocess_exec(
                _find_uv(),
                *args,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
            )
        except OSError as e:
            raise PluginDependenciesError('Unable to run uv.') from e

        # uv can run the plugin's build code when it reads `pyproject.toml`.
        # Thus, it gets only the requirements.
        try:
            output, _ = await process.communicate('\n'.join(map(str, requirements)).encode())
        except BaseException:
            if process.returncode is None:
                process.kill()
                await process.wait()
            raise

        text = output.decode(errors='replace').strip()
        logger.debug(
            I18nString('platform-plugins-logs-uv_exited', 'uv exited with code %s:\n%s'),
            process.returncode,
            text,
        )
        if process.returncode == 0:
            return None
        if process.returncode == _CONFLICT_CODE:
            return text
        raise PluginDependenciesError(f'uv exited with code {process.returncode}:\n{text}')


def _find_uv() -> Path:
    """Return the path to uv in the current environment."""
    exe = sysconfig.get_config_var('EXE') or ''
    path = Path(sysconfig.get_path('scripts')) / f'uv{exe}'
    if not path.is_file():
        raise PluginDependenciesError(f'uv is not found in {path.parent}.')
    return path
