from __future__ import annotations


__all__ = [
    'PluginManifest',
    'DiscoveredPlugin',
    'IdentifiedPlugin',
    'VerifiedPlugin',
    'FailedPlugin',
]

import tomllib
from typing import Self, Annotated
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ConfigDict, AfterValidator, BeforeValidator
from packaging.utils import canonicalize_name
from packaging.version import Version
from packaging.specifiers import SpecifierSet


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
class FailedPlugin(IdentifiedPlugin):
    error: Exception


class PluginManifest(BaseModel):
    """Validated plugin metadata."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    # [project]
    package: Annotated[str, AfterValidator(canonicalize_name)]
    version: Annotated[Version, BeforeValidator(Version)]
    description: str = ''
    dependencies: tuple[str, ...] = ()

    # [tool.dothub.plugin]
    name: str
    app_version: Annotated[SpecifierSet, BeforeValidator(SpecifierSet)]
    entry_point: str
    locales_path: str | None = None

    @classmethod
    def from_pyproject(cls, path: Path | str) -> Self:
        """Read the manifest from a `pyproject.toml` file."""
        path = Path(path)
        data = tomllib.loads(path.read_text(encoding='utf-8'))
        project = data['project']
        return cls(
            **data['tool']['dothub']['plugin'],
            package=project['name'],
            version=project['version'],
            description=project.get('description', ''),
            dependencies=project.get('dependencies', ()),
        )
