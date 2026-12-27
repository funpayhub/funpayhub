from __future__ import annotations


__all__ = ['PluginRelease', 'PluginsRepository']

from dataclasses import dataclass
from abc import ABC, abstractmethod

from packaging.version import Version

from ..source import PluginSource
from ..manifest import PluginManifest


@dataclass(frozen=True)
class PluginRelease:
    """Plugin version in a repository.

    :param package: Normalized package name.
    :param version: Plugin version.
    :param url: Link to the archive.
    :param sha256: SHA-256 of the archive, in hex.
    """

    package: str
    version: Version
    url: str
    sha256: str


class PluginsRepository(ABC):
    """Finds plugins on a server.

    A repository does not install plugins and does not make them official.
    To install a plugin, pass its source to :meth:`PluginManager.install`.

    :param name: Repository name for the user.
    """

    def __init__(self, name: str) -> None:
        self._name = name

    def __repr__(self) -> str:
        return f'{type(self).__name__}(name={self._name!r})'

    @property
    def name(self) -> str:
        """Repository name for the user."""
        return self._name

    @abstractmethod
    async def get_packages(self) -> list[str]:
        """Return the normalized names of all packages in the repository.

        :raises PluginsRepositoryError: If it is not possible to read the repository.
        """

    async def get_names(self, packages: list[str]) -> dict[str, str]:
        """Return the human-readable names of the packages.

        If the repository does not know the name, the package name replaces it.

        :param packages: Package names.
        :return: Human-readable names by package names, as they are in ``packages``.
        :raises PluginsRepositoryError: If it is not possible to read the repository.
        """
        return {i: i for i in packages}

    @abstractmethod
    async def get_manifest(self, package: str) -> PluginManifest:
        """Return the manifest of the newest version of the package.

        Use it only to show information. :meth:`PluginManager.install` reads the
        manifest from the plugin files.

        :param package: Package name.
        :raises PluginsRepositoryError: If the repository does not have the package, the
            manifest is not valid, or it is not possible to read the repository.
        """

    @abstractmethod
    async def get_versions(self, package: str) -> list[PluginRelease]:
        """Return the releases of the package, the newest version first.

        :param package: Package name.
        :return: Releases, or an empty list if the repository does not have the package.
        :raises PluginsRepositoryError: If it is not possible to read the repository.
        """

    @abstractmethod
    def get_source(self, release: PluginRelease) -> PluginSource:
        """Return the source for a release from this repository.

        :raises PluginInstallationError: If the link of the release is not allowed.
        """
