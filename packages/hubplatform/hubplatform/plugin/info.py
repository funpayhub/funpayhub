from __future__ import annotations


__all__ = [
    'MANIFEST_NAME',
    'PluginManifest',
    'DiscoveredPlugin',
    'IdentifiedPlugin',
    'VerifiedPlugin',
    'FailedPlugin',
    'DependencyConflict',
    'PluginRelease',
]

import tomllib
from typing import Self, Final, Annotated
from dataclasses import dataclass
from pathlib import Path

from pydantic import (
    BaseModel,
    ConfigDict,
    AfterValidator,
    BeforeValidator,
    PlainSerializer,
    field_validator,
)
from packaging.utils import canonicalize_name
from packaging.version import Version
from packaging.specifiers import SpecifierSet
from packaging.requirements import Requirement


MANIFEST_NAME: Final = 'pyproject.toml'
_JSON_STR: Final = PlainSerializer(str, when_used='json')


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


def _refuse_url(requirement: Requirement) -> Requirement:
    if requirement.url is not None:
        raise ValueError(f'Dependency {str(requirement)!r} has a direct URL.')
    return requirement


class PluginManifest(BaseModel):
    """Validated plugin metadata."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    # [project]
    package: Annotated[str, AfterValidator(canonicalize_name)]
    version: Annotated[Version, BeforeValidator(Version), _JSON_STR]
    description: str = ''
    dependencies: tuple[
        Annotated[
            Requirement, BeforeValidator(Requirement), AfterValidator(_refuse_url), _JSON_STR
        ],
        ...,
    ] = ()

    # [tool.dothub.plugin]
    name: str
    app_version: Annotated[SpecifierSet, BeforeValidator(SpecifierSet), _JSON_STR]
    entry_point: str
    locales_path: str | None = None

    @field_validator('entry_point')
    @classmethod
    def _check_entry_point(cls, value: str) -> str:
        module, _, name = value.partition(':')
        if not all(i.isidentifier() for i in (*module.split('.'), name)):
            raise ValueError(
                f'Entry point {value!r} must look like `package.module:Class` '
                f'and contain only valid Python names.'
            )
        return value

    @property
    def entry_package(self) -> str:
        """Top-level package from the entry point."""
        return self.entry_point.partition(':')[0].partition('.')[0]

    def supports_app(self, version: Version) -> bool:
        """Check that the plugin can work with this app version."""
        return self.app_version.contains(version, prereleases=True)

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
