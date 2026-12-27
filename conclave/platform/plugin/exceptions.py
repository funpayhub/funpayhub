from __future__ import annotations


__all__ = [
    'PluginError',
    'PluginIdentificationError',
    'PluginVerificationError',
    'DuplicatePluginsError',
    'PluginInstantiationError',
    'PluginSetupError',
    'DisabledPluginsFileError',
    'PluginDependenciesError',
    'DependencyConflict',
    'PluginDependenciesConflictError',
    'PluginInstallationError',
    'PluginFetchError',
    'PluginAlreadyInstalledError',
    'PreparedPluginNotFoundError',
    'PluginNotInstalledError',
    'OfficialPluginInstalledError',
    'PluginNameReservedError',
    'PluginsRepositoryError',
]

from typing import Literal
from dataclasses import dataclass
from pathlib import Path
from collections.abc import Iterable

from conclave.platform.exceptions import HubPlatformError
from conclave.platform.plugin.stages import DiscoveredPlugin, IdentifiedPlugin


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
    def __init__(self, original: IdentifiedPlugin, duplicate: IdentifiedPlugin) -> None:
        self.original = original
        self.duplicate = duplicate

    def __str__(self) -> str:
        return (
            f'Plugin {self.duplicate.manifest.name!r} at {self.duplicate.path} '
            f'has the same package name as {self.original.manifest.name!r} at '
            f'{self.original.path}.'
        )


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
        self,
        plugin: IdentifiedPlugin,
        stage: Literal['pre_setup', 'post_setup'],
    ) -> None:
        self.plugin = plugin
        self.stage = stage

    def __str__(self) -> str:
        return f'Plugin {self.plugin.path} failed in {self.stage!r}.'


class DisabledPluginsFileError(PluginError):
    """It is not possible to read or save the file with disabled plugins.

    :param path: Path to the file.
    :param msg: Error text.
    """

    def __init__(self, path: Path, *, msg: str) -> None:
        self.path = path
        self.msg = msg

    def __str__(self) -> str:
        return self.msg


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


class PreparedPluginNotFoundError(PluginInstallationError):
    """There is no prepared plugin at this path. It can be already installed or discarded.

    :param path: Path that is not a prepared plugin.
    """

    def __init__(self, path: Path) -> None:
        self.path = path

    def __str__(self) -> str:
        return f'There is no prepared plugin at {self.path}.'


class PluginNotInstalledError(PluginError):
    """There is no plugin at this path.

    :param path: Path that is not a plugin folder.
    """

    def __init__(self, path: Path) -> None:
        self.path = path

    def __str__(self) -> str:
        return f'There is no plugin at {self.path}.'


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
    """An unofficial plugin has the name of a package from a trusted repository.

    :param package: Package name.
    """

    def __init__(self, package: str) -> None:
        self.package = package

    def __str__(self) -> str:
        return (
            f'The name {self.package} belongs to a plugin from a trusted repository. '
            f'This one is unofficial.'
        )


class PluginsRepositoryError(PluginError):
    """It is not possible to read the repository.

    :param repository: Repository name.
    :param details: Reason.
    """

    def __init__(self, repository: str, details: str) -> None:
        self.repository = repository
        self.details = details

    def __str__(self) -> str:
        return f'Unable to read plugin repository {self.repository!r}: {self.details}'
