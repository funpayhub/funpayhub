from __future__ import annotations

import sys
from typing import Final
from dataclasses import asdict
from enum import Enum, auto
from types import MappingProxyType
from pathlib import Path
from importlib import import_module
from importlib.util import find_spec
from collections.abc import Mapping, Iterable, Sequence

from packaging.utils import canonicalize_name
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from hubplatform.plugin.info import (
    MANIFEST_NAME,
    FailedPlugin,
    PluginManifest,
    VerifiedPlugin,
    DiscoveredPlugin,
    IdentifiedPlugin,
)
from hubplatform.logging.loggers import plugin
lazy from hubplatform.app import HubPlatformApp

from .utils import is_plugin_folder_name
from .plugin import Plugin
from .verifier import PluginVerifier
from .exceptions import (
    PluginVerificationError,
    PluginInstantiationError,
    PluginIdentificationError,
)


logger: Final = plugin.loader


class LoaderState(Enum):
    INITIAL = auto()
    DISCOVERED = auto()
    IDENTIFIED = auto()
    VERIFIED = auto()
    DONE = auto()
    FAILED = auto()


class PluginLoader:
    """Finds, checks and loads plugins.

    :param app: App that the plugins get.
    :param trusted_keys: Public keys. A plugin is official if one of them signed it.
    :param disabled_plugins: Package names of the plugins that the loader must not load.
    """

    def __init__(
        self,
        app: HubPlatformApp,
        trusted_keys: Sequence[Ed25519PublicKey],
        disabled_plugins: Iterable[str] = (),
    ) -> None:
        self._app = app
        self._verifier = PluginVerifier(trusted_keys)
        self._disabled_names = {canonicalize_name(i) for i in disabled_plugins}
        self._state = LoaderState.INITIAL

        self._discovered_plugins: list[DiscoveredPlugin] = []
        self._identified_plugins: dict[str, IdentifiedPlugin] = {}
        self._disabled_plugins: dict[str, IdentifiedPlugin] = {}
        self._verified_plugins: dict[str, VerifiedPlugin] = {}
        self._failed_plugins: dict[str, FailedPlugin] = {}
        self._instantiated_plugins: dict[str, Plugin] = {}
        self._loaded_plugins: dict[str, Plugin] = {}

    @property
    def app(self) -> HubPlatformApp:
        return self._app

    @property
    def discovered_plugins(self) -> Sequence[DiscoveredPlugin]:
        """All plugin folders that the loader found."""
        return tuple(self._discovered_plugins)

    @property
    def identified_plugins(self) -> Mapping[str, IdentifiedPlugin]:
        """Enabled plugins with a valid manifest."""
        return MappingProxyType(self._identified_plugins)

    @property
    def disabled_plugins(self) -> Mapping[str, IdentifiedPlugin]:
        """Plugins that the user disabled."""
        return MappingProxyType(self._disabled_plugins)

    @property
    def verified_plugins(self) -> Mapping[str, VerifiedPlugin]:
        """Plugins that the loader can instantiate."""
        return MappingProxyType(self._verified_plugins)

    @property
    def failed_plugins(self) -> Mapping[str, FailedPlugin]:
        """Plugins that the loader rejected before their code ran.

        The key is the package name, or the plugin path if the manifest is not valid.
        """
        return MappingProxyType(self._failed_plugins)

    @property
    def instantiated_plugins(self) -> Mapping[str, Plugin]:
        """Plugin instances."""
        return MappingProxyType(self._instantiated_plugins)

    def discover(self, path: str | Path) -> None:
        """Find plugin folders in ``path``."""
        if self._state is not LoaderState.INITIAL:
            return

        path = Path(path)
        if not path.is_dir():
            self._state = LoaderState.DISCOVERED
            return

        path = path.resolve()

        for i in path.iterdir():
            if not i.is_dir():
                continue
            if not is_plugin_folder_name(i.name):
                continue
            if not (i / MANIFEST_NAME).is_file():
                continue

            self._discovered_plugins.append(DiscoveredPlugin(path=i))

        self._state = LoaderState.DISCOVERED

    def identify(self) -> None:
        """Read the manifests of the discovered plugins.

        This method does not run plugin code.
        """
        if self._state is not LoaderState.DISCOVERED:
            return

        for i in self._discovered_plugins:
            try:
                manifest = PluginManifest.from_pyproject(i.path / MANIFEST_NAME)
            except Exception as e:
                logger.warning('Unable to identify plugin %s.', i.path, exc_info=True)
                error = PluginIdentificationError(i)
                error.__cause__ = e
                self._failed_plugins[str(i.path)] = FailedPlugin(
                    path=i.path, manifest=None, error=error
                )
                continue

            msg = None
            if (
                manifest.package in self._identified_plugins
                or manifest.package in self._disabled_plugins
            ):
                msg = f'Plugin package {manifest.package!r} is already identified.'
            elif manifest.package in self._disabled_names:
                self._disabled_plugins[manifest.package] = IdentifiedPlugin(
                    **asdict(i), manifest=manifest
                )
                continue
            elif not manifest.supports_app(self._app.version):
                msg = (
                    f'Plugin {i.path} requires app version {manifest.app_version}, '
                    f'but current version is {self._app.version}.'
                )

            if msg is not None:
                logger.warning(msg)
                self._failed_plugins[manifest.package] = FailedPlugin(
                    **asdict(i),
                    manifest=manifest,
                    error=PluginIdentificationError(i, msg=msg),
                )
                continue

            self._identified_plugins[manifest.package] = IdentifiedPlugin(
                **asdict(i), manifest=manifest
            )

        self._state = LoaderState.IDENTIFIED

    def verify(self) -> None:
        """Check the signatures and files of the identified plugins.

        This method does not run plugin code.
        """
        if self._state is not LoaderState.IDENTIFIED:
            return

        for name, i in self._identified_plugins.items():
            try:
                self._verified_plugins[name] = self.verify_plugin(i)
            except PluginVerificationError as e:
                logger.warning('Unable to verify plugin %s.', i.path, exc_info=True)
                self._failed_plugins[name] = FailedPlugin(
                    path=i.path, manifest=i.manifest, error=e
                )

        self._state = LoaderState.VERIFIED

    def verify_plugin(self, plugin: IdentifiedPlugin) -> VerifiedPlugin:
        """Check the signature and files of one plugin.

        This method does not change the lists of plugins.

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

    def instantiate(self) -> None:
        """Import and instantiate the verified plugins.

        :raises PluginInstantiationError: If a plugin fails. The app must then
            restart in safe mode, because plugin code can already have changed it.
        """
        if self._state is not LoaderState.VERIFIED:
            return

        for i in self._verified_plugins.values():
            try:
                self._instantiated_plugins[i.manifest.package] = self._instantiate_plugin(i)
            except PluginInstantiationError:
                self._state = LoaderState.FAILED
                raise
            except Exception as e:
                self._state = LoaderState.FAILED
                raise PluginInstantiationError(i) from e

        self._state = LoaderState.DONE

    def _instantiate_plugin(self, plugin: IdentifiedPlugin) -> Plugin:
        module_name, _, class_name = plugin.manifest.entry_point.partition(':')
        package = plugin.manifest.entry_package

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
