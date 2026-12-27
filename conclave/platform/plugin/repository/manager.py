from __future__ import annotations


__all__ = ['PluginRepositoriesManager']

from types import MappingProxyType
from collections.abc import Mapping

from .base import PluginsRepository


class PluginRepositoriesManager:
    """Stores plugin repositories by ID."""

    def __init__(self) -> None:
        self._repositories: dict[str, PluginsRepository] = {}

    def add_repository(self, id: str, repository: PluginsRepository) -> None:
        """Add a repository.

        :param id: Repository ID.
        :param repository: Repository to add.
        :raises ValueError: If the ID is already in use.
        """
        if id in self._repositories:
            raise ValueError(f'Plugin repository {id!r} already exists.')
        self._repositories[id] = repository

    def remove_repository(self, id: str) -> None:
        """Remove a repository.

        :param id: Repository ID.
        :raises KeyError: If there is no repository with this ID.
        """
        if id not in self._repositories:
            raise KeyError(f'There is no plugin repository {id!r}.')
        del self._repositories[id]

    @property
    def repositories(self) -> Mapping[str, PluginsRepository]:
        """Repositories by ID."""
        return MappingProxyType(self._repositories)
