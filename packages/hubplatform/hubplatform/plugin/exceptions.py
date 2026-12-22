from __future__ import annotations


__all__ = [
    'PluginError',
    'PluginIdentificationError',
    'PluginVerificationError',
    'PluginInstantiationError',
]

from hubplatform.exceptions import HubPlatformError
from hubplatform.plugin.info import DiscoveredPlugin, IdentifiedPlugin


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
