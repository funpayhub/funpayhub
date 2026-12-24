from __future__ import annotations


__all__ = [
    'PluginError',
    'PluginIdentificationError',
    'PluginVerificationError',
    'DuplicatePluginsError',
    'PluginInstantiationError',
    'PluginSetupError',
    'PluginDependenciesError',
    'DependencyConflict',
    'PluginDependenciesConflictError',
    'PluginInstallationError',
    'PluginFetchError',
    'PluginAlreadyInstalledError',
    'OfficialPluginInstalledError',
    'PluginNameReservedError',
    'PluginRepositoryError',
]

from typing import Literal
from dataclasses import dataclass
from pathlib import Path
from collections.abc import Mapping, Iterable, Sequence

from hubplatform.exceptions import HubPlatformError
from hubplatform.plugin.stages import DiscoveredPlugin, IdentifiedPlugin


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


class DuplicatePluginsError(PluginError):
    """The plugins folder has several copies of the same plugin.

    :param duplicates: Package names and the folders of all their copies.
    """

    def __init__(self, duplicates: Mapping[str, Sequence[Path]]) -> None:
        self.duplicates = duplicates

    def __str__(self) -> str:
        copies = '; '.join(
            f'{name} ({", ".join(map(str, paths))})' for name, paths in self.duplicates.items()
        )
        return f'Several copies of the same plugin are installed: {copies}.'


class PluginInstantiationError(PluginError):
    def __init__(self, plugin: IdentifiedPlugin, *, msg: str | None = None) -> None:
        self.plugin = plugin
        self.msg = msg if msg is not None else f'Could not instantiate plugin {plugin.path}.'

    def __str__(self) -> str:
        return self.msg


class PluginSetupError(PluginError):
    """A setup stage of the plugin failed.

    :param plugin: Plugin that failed.
    :param stage: Stage that failed.
    """

    def __init__(
        self, plugin: IdentifiedPlugin, stage: Literal['pre_setup', 'post_setup']
    ) -> None:
        self.plugin = plugin
        self.stage = stage

    def __str__(self) -> str:
        return f'Plugin {self.plugin.path} failed in {self.stage!r}.'


class PluginDependenciesError(PluginError):
    """The dependencies of the plugins are not installed."""


@dataclass(frozen=True)
class DependencyConflict:
    """Plugins whose dependencies cannot be installed together.

    :param plugins: Package names. One name means that the plugin conflicts with the app.
    :param details: Original error text.
    """

    plugins: tuple[str, ...]
    details: str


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


class PluginInstallationError(PluginError):
    """The plugin is not installed."""


class PluginFetchError(PluginInstallationError):
    """It is not possible to get the plugin files."""


class PluginAlreadyInstalledError(PluginInstallationError):
    """The package of the plugin is already installed.

    :param plugin: Installed plugin.
    """

    def __init__(self, plugin: IdentifiedPlugin) -> None:
        self.plugin = plugin

    def __str__(self) -> str:
        return (
            f'Plugin {self.plugin.manifest.package} {self.plugin.manifest.version} '
            f'is already installed in {self.plugin.path}.'
        )


class OfficialPluginInstalledError(PluginInstallationError):
    """An unofficial plugin cannot replace the installed official plugin.

    :param plugin: Installed official plugin.
    """

    def __init__(self, plugin: IdentifiedPlugin) -> None:
        self.plugin = plugin

    def __str__(self) -> str:
        return (
            f'This is not the official {self.plugin.manifest.name}. '
            f'To install it, remove the official one first.'
        )


class PluginNameReservedError(PluginInstallationError):
    """An unofficial plugin has the name of a package from the official repository.

    :param package: Package name.
    """

    def __init__(self, package: str) -> None:
        self.package = package

    def __str__(self) -> str:
        return f'The name {self.package} belongs to an official plugin. This one is unofficial.'


class PluginRepositoryError(PluginError):
    """It is not possible to read the repository.

    :param repository: Repository name.
    :param details: Reason.
    """

    def __init__(self, repository: str, details: str) -> None:
        self.repository = repository
        self.details = details

    def __str__(self) -> str:
        return f'Unable to read plugin repository {self.repository!r}: {self.details}'
