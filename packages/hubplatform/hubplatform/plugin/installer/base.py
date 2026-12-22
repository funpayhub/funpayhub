from __future__ import annotations


__all__ = ['PluginInstaller']

from abc import ABC, abstractmethod
from pathlib import Path


class PluginInstaller(ABC):
    """Gets the files of a plugin.

    An installer does not check the plugin and does not change the plugins folder.
    To install a plugin, use :meth:`PluginManager.install`.
    """

    @abstractmethod
    async def unpack(self, destination: Path) -> Path:
        """Put the plugin files into ``destination``.

        The installer can also keep its own temporary files there. The manager
        takes only the returned folder and deletes the rest.
        This method does not run plugin code.

        :param destination: Empty temporary folder.
        :return: Folder with the plugin manifest: ``destination`` or a folder inside it.
        :raises PluginInstallationError: If it is not possible to get the files.
        """
