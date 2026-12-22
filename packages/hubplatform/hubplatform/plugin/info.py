from __future__ import annotations


__all__ = [
    'PluginManifest',
    'DiscoveredPlugin',
    'IdentifiedPlugin',
    'VerifiedPlugin',
    'FailedPlugin',
    'DependencyConflict',
]

import tomllib
from typing import Self, Annotated
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ConfigDict, AfterValidator, BeforeValidator
from packaging.utils import canonicalize_name
from packaging.version import Version
from packaging.specifiers import SpecifierSet
from packaging.requirements import Requirement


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


@dataclass(frozen=True)
class DependencyConflict:
    """Plugins whose dependencies cannot be installed together.

    :param plugins: Package names. One name means that the plugin conflicts with the app.
    :param details: Original error text.
    """

    plugins: tuple[str, ...]
    details: str


def _refuse_url(requirement: Requirement) -> Requirement:
    if requirement.url is not None:
        raise ValueError(f'Dependency {str(requirement)!r} has a direct URL.')
    return requirement


class PluginManifest(BaseModel):
    """Validated plugin metadata."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    # [project]
    package: Annotated[str, AfterValidator(canonicalize_name)]
    version: Annotated[Version, BeforeValidator(Version)]
    description: str = ''
    dependencies: tuple[
        Annotated[Requirement, BeforeValidator(Requirement), AfterValidator(_refuse_url)], ...
    ] = ()

    # [tool.dothub.plugin]
    name: str
    app_version: Annotated[SpecifierSet, BeforeValidator(SpecifierSet)]
    entry_point: str
    locales_path: str | None = None

    @classmethod
    def from_pyproject(cls, path: Path | str) -> Self:
        """Read the manifest from a ``pyproject.toml`` file."""
        path = Path(path)
        data = tomllib.loads(path.read_text(encoding='utf-8'))
        project = data['project']
        if 'dependencies' in project.get('dynamic', ()):
            raise ValueError('Dynamic dependencies are not supported.')
        return cls(
            **data['tool']['dothub']['plugin'],
            package=project['name'],
            version=project['version'],
            description=project.get('description', ''),
            dependencies=project.get('dependencies', ()),
        )
