from __future__ import annotations


__all__ = [
    'DiscoveredPlugin',
    'IdentifiedPlugin',
    'DisabledPlugin',
    'VerifiedPlugin',
    'FailedPlugin',
]

from typing import Self
from dataclasses import asdict, dataclass
from pathlib import Path

from .manifest import PluginManifest


@dataclass(frozen=True)
class DiscoveredPlugin:
    path: Path


@dataclass(frozen=True)
class IdentifiedPlugin(DiscoveredPlugin):
    manifest: PluginManifest


@dataclass(frozen=True)
class DisabledPlugin(IdentifiedPlugin):
    pass


@dataclass(frozen=True)
class VerifiedPlugin(IdentifiedPlugin):
    trusted: bool

    @classmethod
    def from_identified_plugin(cls, plugin: IdentifiedPlugin, trusted: bool) -> Self:
        return cls(
            **asdict(plugin),
            trusted=trusted,
        )


@dataclass(frozen=True)
class FailedPlugin(IdentifiedPlugin):
    """Rejected plugin.

    :param error: Reason for the rejection.
    """

    error: Exception

    @classmethod
    def from_plugin(cls, plugin: DiscoveredPlugin | IdentifiedPlugin, error: Exception) -> Self:
        return cls(
            **asdict(plugin),
            error=error,
        )
