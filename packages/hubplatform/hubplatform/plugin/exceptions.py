from __future__ import annotations


__all__ = [
    'PluginError',
    'PluginIdentificationError',
    'PluginVerificationError',
    'PluginInstantiationError',
    'PluginDependenciesError',
    'PluginDependenciesConflictError',
]

from collections.abc import Iterable

from hubplatform.exceptions import HubPlatformError
from hubplatform.plugin.info import DiscoveredPlugin, IdentifiedPlugin, DependencyConflict


class PluginError(HubPlatformError):
    pass


class PluginIdentificationError(PluginError):
    def __init__(self, plugin: DiscoveredPlugin, *, msg: str | None = None) -> None:
        self.plugin = plugin
        self.msg = msg if msg is not None else f'Could not identify plugin {plugin.path}.'

    def __str__(self) -> str:
        return self.msg


class PluginVerificationError(PluginError):
    def __init__(self, plugin: IdentifiedPlugin, *, msg: str | None = None) -> None:
        self.plugin = plugin
        self.msg = msg if msg is not None else f'Could not verify plugin {plugin.path}.'

    def __str__(self) -> str:
        return self.msg


class PluginInstantiationError(PluginError):
    def __init__(self, plugin: IdentifiedPlugin, *, msg: str | None = None) -> None:
        self.plugin = plugin
        self.msg = msg if msg is not None else f'Could not instantiate plugin {plugin.path}.'

    def __str__(self) -> str:
        return self.msg


class PluginDependenciesError(PluginError):
    """The dependencies of the plugins are not installed."""


class PluginDependenciesConflictError(PluginDependenciesError):
    """The dependencies of the plugins cannot be installed together.

    :param conflicts: Conflicts that the installer found.
        Empty if the conflicting plugins are not known.
    :param details: Original error text.
    """

    def __init__(self, conflicts: Iterable[DependencyConflict], *, details: str) -> None:
        self.conflicts = tuple(conflicts)
        self.details = details

    def __str__(self) -> str:
        return f'Plugin dependencies conflict:\n{self.details}'
