from __future__ import annotations


__all__ = ['PluginRepository']

from abc import ABC, abstractmethod

from ..info import PluginRelease
from ..installer import PluginInstaller


class PluginRepository(ABC):
    """Finds plugins on a server.

    A repository does not install plugins and does not make them official.
    To install a plugin, pass its installer to :meth:`PluginManager.install`.

    :param name: Repository name for the user.
    """

    def __init__(self, name: str) -> None:
        self._name = name

    @property
    def name(self) -> str:
        """Repository name for the user."""
        return self._name

    @abstractmethod
    async def get_packages(self) -> list[str]:
        """Return the normalized names of all packages in the repository.

        :raises PluginRepositoryError: If it is not possible to read the repository.
        """

    @abstractmethod
    async def get_versions(self, package: str) -> list[PluginRelease]:
        """Return the releases of the package, the newest version first.

        :param package: Package name.
        :return: Releases, or an empty list if the repository does not have the package.
        :raises PluginRepositoryError: If it is not possible to read the repository.
        """

    @abstractmethod
    def get_installer(self, release: PluginRelease) -> PluginInstaller:
        """Return the installer for a release from this repository.

        :raises PluginInstallationError: If the link of the release is not allowed.
        """
