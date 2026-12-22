from __future__ import annotations


__all__ = ['PluginLoader']

import sys
from pathlib import Path
from importlib import import_module
from importlib.util import find_spec
from collections.abc import Iterator, Sequence

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

lazy from hubplatform.app import HubPlatformApp

from .info import (
    MANIFEST_NAME,
    PluginManifest,
    VerifiedPlugin,
    DiscoveredPlugin,
    IdentifiedPlugin,
)
from .utils import is_plugin_folder_name
from .plugin import Plugin
from .verifier import PluginVerifier
from .exceptions import (
    PluginVerificationError,
    PluginInstantiationError,
    PluginIdentificationError,
)


class PluginLoader:
    """Finds, checks and loads plugins. Does not remember them.

    :param app: App that the plugins get.
    :param trusted_keys: Public keys. A plugin is official if one of them signed it.
    """

    def __init__(self, app: HubPlatformApp, trusted_keys: Sequence[Ed25519PublicKey]) -> None:
        self._app = app
        self._verifier = PluginVerifier(trusted_keys)

    @property
    def app(self) -> HubPlatformApp:
        return self._app

    def discover(self, path: str | Path) -> Iterator[DiscoveredPlugin]:
        """Find plugin folders in ``path``.

        This method does not read the manifests.

        :param path: Folder with plugins. If it does not exist, there are no plugins.
        """
        path = Path(path).resolve()
        if not path.is_dir():
            return

        for i in path.iterdir():
            if i.is_dir() and is_plugin_folder_name(i.name) and (i / MANIFEST_NAME).is_file():
                yield DiscoveredPlugin(path=i)

    def identify(self, path: str | Path) -> IdentifiedPlugin:
        """Read the manifest and check that the app can load the plugin.

        This method does not run plugin code.

        :param path: Plugin folder.
        :raises PluginIdentificationError: If the manifest is not valid, the package from
            the entry point is missing, or the plugin does not support the app version.
            If the manifest is valid, the ``plugin`` of the error is an
            :class:`IdentifiedPlugin`.
        """
        path = Path(path)
        try:
            manifest = PluginManifest.from_pyproject(path / MANIFEST_NAME)
        except Exception as e:
            raise PluginIdentificationError(
                DiscoveredPlugin(path=path), msg=f'Unable to read the plugin manifest: {e}'
            ) from e

        plugin = IdentifiedPlugin(path=path, manifest=manifest)
        package = manifest.entry_package
        if not package.isidentifier() or not (
            (path / package).is_dir() or (path / f'{package}.py').is_file()
        ):
            raise PluginIdentificationError(
                plugin,
                msg=f'Plugin {manifest.package} {manifest.version} has no package {package!r}.',
            )

        if not manifest.supports_app(self._app.version):
            raise PluginIdentificationError(
                plugin,
                msg=f'Plugin {manifest.package} {manifest.version} requires app version '
                f'{manifest.app_version}, but current version is {self._app.version}.',
            )
        return plugin

    def verify(self, plugin: IdentifiedPlugin) -> VerifiedPlugin:
        """Check the signature and files of the plugin.

        This method does not run plugin code.

        :raises PluginVerificationError: If the signature is not trusted or the
            files are modified.
        """
        try:
            official = self._verifier.verify(plugin)
        except PluginVerificationError:
            raise
        except Exception as e:
            raise PluginVerificationError(plugin) from e
        return VerifiedPlugin(path=plugin.path, manifest=plugin.manifest, official=official)

    def is_signed(self, plugin: IdentifiedPlugin) -> bool:
        """See :meth:`PluginVerifier.is_signed`."""
        return self._verifier.is_signed(plugin)

    def instantiate(self, plugin: VerifiedPlugin) -> Plugin:
        """Import the plugin and create its object.

        :raises PluginInstantiationError: If the plugin fails. The app must then
            restart in safe mode, because plugin code can already have changed it.
        """
        module_name, _, class_name = plugin.manifest.entry_point.partition(':')
        package = plugin.manifest.entry_package
        try:
            if find_spec(package):
                raise PluginInstantiationError(
                    plugin,
                    msg=f'Unable to instantiate plugin {plugin.path}: '
                    f'package name {package!r} is already in use.',
                )

            sys.path.append(str(plugin.path))
            plugin_class = getattr(import_module(module_name), class_name)
            if not isinstance(plugin_class, type) or not issubclass(plugin_class, Plugin):
                raise PluginInstantiationError(
                    plugin,
                    msg=f'Unable to instantiate plugin {plugin.path}: '
                    f'{plugin.manifest.entry_point!r} is not a subclass of `Plugin`.',
                )
            return plugin_class(self._app, plugin.path, plugin.manifest)
        except PluginInstantiationError:
            raise
        except Exception as e:
            raise PluginInstantiationError(plugin) from e
