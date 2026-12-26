from __future__ import annotations


__all__ = ['MANIFEST_NAME', 'PluginManifest']

import tomllib
from typing import Self, Final, Annotated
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


class PluginManifest(BaseModel):
    """Validated plugin metadata."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    # [project]
    package: Annotated[str, AfterValidator(canonicalize_name)]
    version: Annotated[Version, BeforeValidator(Version), _JSON_STR]
    description: str = ''
    dependencies: tuple[Annotated[Requirement, BeforeValidator(Requirement), _JSON_STR], ...] = ()

    # [tool.conclave.plugin]
    name: str
    app_version: Annotated[SpecifierSet, BeforeValidator(SpecifierSet), _JSON_STR]
    entry_point: str

    @field_validator('entry_point')
    @classmethod
    def _check_entry_point(cls, value: str) -> str:
        module, _, name = value.partition(':')
        if not all(i.isidentifier() for i in (*module.split('.'), name)):
            raise ValueError('Entry point must contain only valid Python names.')
        return value

    @property
    def module_name(self) -> str:
        """Full module name from the entry point."""
        return self.entry_point.partition(':')[0]

    @property
    def class_name(self) -> str:
        """Plugin class name from the entry point."""
        return self.entry_point.partition(':')[2]

    @property
    def entry_package(self) -> str:
        """Top-level package from the entry point."""
        return self.module_name.partition('.')[0]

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
            **data['tool']['conclave']['plugin'],
            package=project['name'],
            version=project['version'],
            description=project.get('description', ''),
            dependencies=project.get('dependencies', ()),
        )
