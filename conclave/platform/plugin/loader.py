from __future__ import annotations


__all__ = ['PluginLoader']

import sys
from typing import Final
from pathlib import Path
from importlib import import_module
from importlib.util import find_spec
from collections.abc import Iterator, Sequence

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from conclave.platform.i18n import I18nString
from conclave.platform.logging.loggers import plugin as plugin_loggers
lazy from conclave.platform.app import HubPlatformApp

from .plugin import Plugin
from .stages import VerifiedPlugin, DiscoveredPlugin, IdentifiedPlugin
from .manifest import MANIFEST_NAME, PluginManifest
from .verifier import PluginVerifier
from .exceptions import PluginInstantiationError, PluginIdentificationError


logger: Final = plugin_loggers.loader


class PluginLoader:
    """Finds and loads plugins. Does not remember them.

    :param trusted_keys: Public keys. A plugin is official if one of them signed it.
    """

    def __init__(self, trusted_keys: Sequence[Ed25519PublicKey]) -> None:
        self._verifier = PluginVerifier(trusted_keys)

    @property
    def verifier(self) -> PluginVerifier:
        """Verifier that checks signatures and files of plugins."""
        return self._verifier

    def discover(self, path: str | Path) -> Iterator[DiscoveredPlugin]:
        """Find plugin folders in ``path``.

        This method does not read the manifests and skips hidden folders.

        :param path: Folder with plugins. If it does not exist, there are no plugins.
        """
        path = Path(path).resolve()
        if not path.is_dir():
            logger.debug(
                I18nString('platform-plugins-logs-no_folder', 'Plugins folder %s does not exist.'),
                path,
            )
            return

        for i in path.iterdir():
            if not i.name.startswith('.') and (i / MANIFEST_NAME).is_file():
                logger.debug(I18nString('platform-plugins-logs-found', 'Found a plugin at %s.'), i)
                yield DiscoveredPlugin(path=i)
            elif not i.name.startswith('.') and i.is_dir():
                logger.debug(
                    I18nString(
                        'platform-plugins-logs-no_manifest',
                        'Folder %s has no %s. Skipping.',
                    ),
                    i,
                    MANIFEST_NAME,
                )

    def identify(self, path: str | Path) -> IdentifiedPlugin:
        """Read the manifest and check that the plugin has its package.

        This method does not run plugin code.

        :param path: Plugin folder.
        :raises PluginIdentificationError: If the manifest is not valid or the package
            from the entry point is missing. If the manifest is valid, the ``plugin`` of
            the error is an :class:`IdentifiedPlugin`.
        """
        path = Path(path)
        try:
            manifest = PluginManifest.from_pyproject(path / MANIFEST_NAME)
        except Exception as e:
            raise PluginIdentificationError(
                DiscoveredPlugin(path=path),
                msg=f'Unable to read the plugin manifest: {e}',
            ) from e

        plugin = IdentifiedPlugin(path=path, manifest=manifest)
        package = manifest.entry_package
        if not (path / package).is_dir() and not (path / f'{package}.py').is_file():
            raise PluginIdentificationError(
                plugin,
                msg=f'Plugin {manifest.package} {manifest.version} has no package {package!r}.',
            )
        logger.debug(
            I18nString('platform-plugins-logs-identified', 'Plugin at %s is %s %s.'),
            path,
            manifest.package,
            manifest.version,
        )
        return plugin

    def instantiate(self, plugin: VerifiedPlugin, app: HubPlatformApp) -> Plugin:
        """Import the plugin and create its object.

        :param plugin: Plugin to load.
        :param app: App that the plugin gets.
        :raises PluginInstantiationError: If the plugin fails. The app must then
            restart in safe mode, because plugin code can already have changed it.
        """
        manifest = plugin.manifest
        package = manifest.entry_package
        try:
            if find_spec(package):
                raise PluginInstantiationError(
                    plugin,
                    msg=f'Unable to instantiate plugin {plugin.path}: '
                    f'package name {package!r} is already in use.',
                )

            logger.debug(
                I18nString('platform-plugins-logs-importing', 'Importing %s of plugin %s...'),
                manifest.entry_point,
                manifest.package,
            )
            sys.path.append(str(plugin.path))
            plugin_class = getattr(import_module(manifest.module_name), manifest.class_name)
            if not isinstance(plugin_class, type) or not issubclass(plugin_class, Plugin):
                raise PluginInstantiationError(
                    plugin,
                    msg=f'Unable to instantiate plugin {plugin.path}: '
                    f'{manifest.entry_point!r} is not a subclass of `Plugin`.',
                )
            return plugin_class(app, plugin.path, manifest)
        except PluginInstantiationError:
            raise
        except Exception as e:
            raise PluginInstantiationError(plugin) from e
