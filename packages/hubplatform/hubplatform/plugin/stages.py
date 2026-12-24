from __future__ import annotations


__all__ = [
    'DiscoveredPlugin',
    'IdentifiedPlugin',
    'VerifiedPlugin',
    'FailedPlugin',
]

from dataclasses import dataclass
from pathlib import Path

from .manifest import PluginManifest


@dataclass(frozen=True)
class DiscoveredPlugin:
    path: Path


@dataclass(frozen=True)
class IdentifiedPlugin(DiscoveredPlugin):
    manifest: PluginManifest


@dataclass(frozen=True)
class VerifiedPlugin(IdentifiedPlugin):
    official: bool


@dataclass(frozen=True)
class FailedPlugin(DiscoveredPlugin):
    """Rejected plugin.

    :param manifest: Plugin manifest, or ``None`` if it is not valid.
    :param error: Reason for the rejection.
    """

    manifest: PluginManifest | None
    error: Exception
