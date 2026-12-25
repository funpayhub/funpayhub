from __future__ import annotations


__all__ = ['Plugin']

from pathlib import Path

from .manifest import PluginManifest
lazy from ..app import HubPlatformApp


class Plugin:
    def __init__(self, app: HubPlatformApp, path: Path, manifest: PluginManifest) -> None:
        self._app = app
        self._path = path
        self._manifest = manifest

    @property
    def app(self) -> HubPlatformApp:
        return self._app

    @property
    def path(self) -> Path:
        return self._path

    @property
    def manifest(self) -> PluginManifest:
        return self._manifest

    async def pre_setup(self) -> None:
        pass

    async def post_setup(self) -> None:
        pass
