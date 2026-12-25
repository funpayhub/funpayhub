from __future__ import annotations


__all__ = ['PluginSource']

from abc import ABC, abstractmethod
from pathlib import Path

from ..exceptions import PluginFetchError


class PluginSource(ABC):
    """Gets the files of a plugin.

    A source does not check the plugin and does not change the plugins folder.
    To install a plugin, use :meth:`PluginsManager.prepare`.
    """

    async def fetch(self, destination: Path) -> None:
        """Put the plugin files into ``destination``.

        ``destination`` becomes the plugin folder, with the manifest directly in it.
        It must contain only the files of the plugin. If this method fails, some files
        can stay there. This method does not run plugin code.

        :param destination: Empty folder.
        :raises PluginFetchError: If it is not possible to get the files.
        """
        try:
            await self._fetch(destination)
        except PluginFetchError:
            raise
        except Exception as e:
            reason = str(e) or type(e).__name__
            raise PluginFetchError(f'Unable to get the plugin files: {reason}') from e

    @abstractmethod
    async def _fetch(self, destination: Path) -> None:
        """Put the plugin files into ``destination``. See :meth:`fetch`.

        :param destination: Empty folder.
        :raises Exception: If it is not possible to get the files. :meth:`fetch` turns
            all errors into :class:`PluginFetchError`.
        """
