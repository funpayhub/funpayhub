from __future__ import annotations


__all__ = ['HubPlatformApp', 'AppState']

import signal
import asyncio
from typing import Any
from enum import Enum, auto
from types import MappingProxyType
from pathlib import Path
from contextlib import suppress
from collections import defaultdict
from collections.abc import Mapping, Sequence

from pyconfigtree import Node, Properties, MutableParameter
from packaging.version import Version
from pyconfigtree.parameter.base import ParameterHookTypes
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from conclave.platform.core import convert_exceptions
from conclave.platform.i18n import Translator, FluentTranslator
from conclave.platform.runtime import ExitCodes, signal_healthy
from conclave.platform.app.context import AppContext
from conclave.platform.goods_source import GoodsSourcesManager
from conclave.platform.plugin.loader import PluginLoader
from conclave.platform.plugin.manager import PluginsManager
from conclave.platform.app.environment import AppEnvironment, app_environment
from conclave.platform.logging.loggers import app
from conclave.platform.plugin.exceptions import PluginError, PluginDependenciesError
from conclave.platform.expressions.manager import ExpressionsManager

from .exceptions import AppSetupError, ComponentExtensionInstallError
from .dispatching import (
    Router,
    Dispatcher,
    NodeAttachedEvent,
    NodeDetachedEvent,
    ParameterValueChangedEvent,
)
from .app_component import ComponentExtension, HubPlatformAppComponent


STOP_SIGNALS = (signal.SIGINT, signal.SIGTERM)


class AppState(Enum):
    INITIALIZED = auto()
    SETTING_UP = auto()
    READY = auto()
    RUNNING = auto()
    STOPPING = auto()


class HubPlatformApp:
    """Main object of the app.

    :param load_plugins: Run plugins from the plugins folder. If ``False``, the plugin
        manager works in safe mode: it finds and checks plugins, but does not run their code.
    :param plugins_path: Folder with plugins.
    :param disabled_plugins_path: Text file with disabled plugins, one package name per line.
    """

    def __init__(
        self,
        version: Version | str,
        properties: Properties,
        *,
        goods_manager: GoodsSourcesManager | None = None,
        expressions_manager: ExpressionsManager | None = None,
        translator: Translator | None = None,
        components: Sequence[HubPlatformAppComponent] = (),
        load_plugins: bool = True,
        plugins_trusted_keys: Sequence[Ed25519PublicKey] = (),
        plugins_path: Path | str = Path('plugins'),
        disabled_plugins_path: Path | str = Path('plugins/.disabled'),
    ) -> None:
        self._version = version if isinstance(version, Version) else Version(version)
        self._properties = properties
        self._app_context = AppContext()
        self._env = app_environment()

        self._components: dict[str, HubPlatformAppComponent] = {}
        for component in components:
            if component.component_name in self._components:
                raise RuntimeError(f'Component {component.component_name} already added.')
            self._components[component.component_name] = component

        self._component_extensions: dict[str, list[ComponentExtension]] = defaultdict(list)

        self._goods_manager = goods_manager if goods_manager is not None else GoodsSourcesManager()
        self._expressions_manager = (
            expressions_manager
            if expressions_manager is not None
            else ExpressionsManager(self._app_context)
        )
        self._translator = translator if translator is not None else FluentTranslator()
        self._router = Router(name='HubPlatformApp')
        self._dispatcher = Dispatcher(router=self._router, event_context=self._app_context)

        self._properties.on_node_attached_hook = self._on_node_attached_hook
        self._properties.on_node_detached_hook = self._on_node_detached_hook
        self._properties._hooks[ParameterHookTypes.PARAMETER_VALUE_CHANGED] = (
            self._on_parameter_value_changed_hook
        )

        self._stop_signal = asyncio.Event()
        self._stopped_signal = asyncio.Event()
        self._state = AppState.INITIALIZED
        self._exit_code: int = ExitCodes.SHUTDOWN

        # todo: repositories.
        self._plugin_manager = PluginsManager(
            app=self,
            plugins_dir=plugins_path,
            loader=PluginLoader(trusted_keys=plugins_trusted_keys),
            disabled_plugins_path=disabled_plugins_path,
            safe_mode=not load_plugins,
        )

    async def _on_node_attached_hook(self, attached_node: Node, attached_to: Node) -> None:
        event = NodeAttachedEvent(attached_node=attached_node, attached_to=attached_to)
        await self._dispatcher.propagate_event(event)

    async def _on_node_detached_hook(self, detached_node: Node, detached_from: Node) -> None:
        event = NodeDetachedEvent(detached_node=detached_node, detached_from=detached_from)
        await self._dispatcher.propagate_event(event)

    async def _on_parameter_value_changed_hook(self, parameter: MutableParameter[Any]) -> None:
        event = ParameterValueChangedEvent(parameter=parameter)
        await self._dispatcher.propagate_event(event)

    def _check_state(self, *state: AppState) -> None:
        if self._state not in state:
            raise RuntimeError(
                f'This operation requires app state {state}, but current state is {self._state}',
            )

    @property
    def state(self) -> AppState:
        """Current app state."""
        return self._state

    @property
    def exit_code(self) -> int:
        """Exit code requested by the last :meth:`stop` call, for the launcher."""
        return self._exit_code

    @property
    def version(self) -> Version:
        """App version."""
        return self._version

    @property
    def properties(self) -> Properties:
        """App properties."""
        return self._properties

    @property
    def goods_manager(self) -> GoodsSourcesManager:
        return self._goods_manager

    @property
    def expressions_manager(self) -> ExpressionsManager:
        return self._expressions_manager

    @property
    def translator(self) -> Translator:
        return self._translator

    @property
    def plugin_manager(self) -> PluginsManager:
        """Manager that installs and loads plugins."""
        return self._plugin_manager

    @property
    def environment(self) -> AppEnvironment:
        return self._env

    @property
    def app_context(self) -> AppContext:
        return self._app_context

    @property
    def dispatcher(self) -> Dispatcher:
        return self._dispatcher

    @property
    def router(self) -> Router:
        return self._router

    @property
    def components(self) -> Mapping[str, HubPlatformAppComponent]:
        return MappingProxyType(self._components)

    def add_component(self, component: HubPlatformAppComponent) -> None:
        self._check_state(AppState.INITIALIZED)
        if not isinstance(component, HubPlatformAppComponent):
            raise TypeError(
                f'Component must be an instance of HubPlatformAppComponent, '
                f'not {type(component).__name__!r}',
            )

        if component.component_name in self._components:
            raise ValueError(f'Component {component.component_name!r} already added.')

        self._components[component.component_name] = component

    def add_component_extension(
        self,
        component_name: str,
        component_extension: ComponentExtension,
    ) -> None:
        self._check_state(AppState.INITIALIZED, AppState.SETTING_UP)
        if not isinstance(component_extension, ComponentExtension):
            raise TypeError(
                f'Component extension must be an instance of `ComponentExtension`, '
                f'not {type(component_extension).__name__!r}',
            )
        self._component_extensions[component_name].append(component_extension)

    @convert_exceptions(
        except_=(AppSetupError, PluginError),
        exception_factory=lambda: AppSetupError(
            'An unexpected error occurred while setting up an app.',
        ),
    )
    async def setup(self) -> None:
        """Load plugins and set up the app with its components.

        :raises PluginError: If plugins fail. The app must restart in safe mode.
        :raises AppSetupError: If another part of the setup fails.
        """
        self._check_state(AppState.INITIALIZED)

        self.app_context.provide('App', 'app', self)
        self.app_context.provide('App', 'translator', self.translator)
        self.app_context.provide('App', 'tr', self.translator)
        self.app_context.provide('App', 'properties', self.properties)
        self.app_context.provide('App', 'expressions_manager', self.expressions_manager)
        self.app_context.provide('App', 'goods_manager', self.goods_manager)
        self.app_context.provide('App', 'app_context', self.app_context)
        self.app_context.provide('App', 'app_env', self.environment)

        try:
            await self._plugin_manager.load()
        except PluginDependenciesError:
            app.main.error(
                'Unable to install plugin dependencies. No plugins loaded.',
                exc_info=True,
            )

        # Plugins can add components only before the state changes.
        await self._plugin_manager.pre_setup()
        self._state = AppState.SETTING_UP

        for component in self._components.values():
            await component.setup(self)

        for component_name, extensions in self._component_extensions.items():
            if component_name not in self._components:
                continue

            component = self._components[component_name]
            for extension in extensions:
                async with convert_exceptions(
                    except_=ComponentExtensionInstallError,
                    exception_factory=lambda: ComponentExtensionInstallError(
                        f'An unexpected error occurred while installing an extension for '
                        f'component {component_name!r}.',
                    ),
                ):
                    await component.install_extension(extension)

        await self._plugin_manager.post_setup()
        await self._app_context.lock()
        self._state = AppState.READY

    async def run(self) -> None:
        self._check_state(AppState.READY)
        self._stop_signal.clear()
        self._stopped_signal.clear()

        tasks: set[asyncio.Task[Any]] = {
            asyncio.create_task(component.run(), name=component.component_name)
            for component in self._components.values()
        }
        stop_task = asyncio.create_task(self._stop_signal.wait(), name='HubPlatformApp.StopSignal')
        tasks.add(stop_task)

        self._state = AppState.RUNNING
        self._add_signal_handlers()
        try:
            signal_healthy()
        except Exception as e:
            app.main.error('Unable to send health signal to the launcher.', exc_info=e)
        to_wait: set[asyncio.Task[Any]] = tasks

        done: set[asyncio.Task[Any]] = set()  # for type checking
        pending: set[asyncio.Task[Any]] = set()  # for type checking
        while True:
            done, pending = await asyncio.wait(to_wait, return_when=asyncio.FIRST_COMPLETED)

            if stop_task not in done:
                _process_done(done, stop_task)
                to_wait = pending
                continue
            break

        if self._state == AppState.STOPPING:
            app.main.info('Stopping the app...')
        else:
            app.main.warning(
                'A stop signal resieved, but state didnt changed. Changing it, stopping the app.',
            )
            self._state = AppState.STOPPING

        _process_done(done, stop_task)
        if not pending:
            self._mark_stopped()
            return

        for i in pending:
            try:
                self._components[i.get_name()].stop()
            except Exception as e:
                app.main.error(
                    'An unexpected error occurred while sending stop request to component %s. '
                    'Cancelling it...',
                    i.get_name(),
                    exc_info=e,
                )
                i.cancel()

        done, pending = await asyncio.wait(pending, timeout=30)
        _process_done(done, stop_task)
        if not pending:
            self._mark_stopped()
            return

        for i in pending:
            app.main.warning(
                "Component %s hasn't been stopped in 30 seconds. Cancelling it ...",
                i.get_name(),
            )
            i.cancel()

        done, pending = await asyncio.wait(pending, timeout=30)
        _process_done(done, stop_task)
        for i in pending:
            app.main.error("Component %s hasn't been cancelled in 30 seconds.", i.get_name())
            # todo: return AppStopState(
            #       stopped_components: set[component],
            #       errored_components: set[component],
            #       not_responding: set[component],
            #   )

        self._mark_stopped()
        return

    def _mark_stopped(self) -> None:
        self._remove_signal_handlers()
        self._stopped_signal.set()
        self._state = AppState.READY
        app.main.info('App stopped.')

    def stop(self, exit_code: int = ExitCodes.SHUTDOWN) -> None:
        """Stop the app.

        :param exit_code: exit code the process should exit with after the app stopped
            (see :attr:`exit_code`); tells the launcher what to do next.
        """
        self._check_state(AppState.RUNNING)
        self._exit_code = exit_code
        self._state = AppState.STOPPING
        self._stop_signal.set()

    async def wait_stopped(self) -> None:
        await self._stopped_signal.wait()

    def _add_signal_handlers(self) -> None:
        loop = asyncio.get_running_loop()
        # Windows does not support signal handlers: Ctrl+C raises KeyboardInterrupt there.
        with suppress(NotImplementedError):
            for sig in STOP_SIGNALS:
                loop.add_signal_handler(sig, self._on_signal, sig)

    def _remove_signal_handlers(self) -> None:
        loop = asyncio.get_running_loop()
        with suppress(NotImplementedError):
            for sig in STOP_SIGNALS:
                loop.remove_signal_handler(sig)

    def _on_signal(self, sig: signal.Signals) -> None:
        app.main.warning('Received %s.', sig.name)
        # The next signal gets the default behavior, so it can stop an app that hangs.
        self._remove_signal_handlers()
        if self._state == AppState.RUNNING:
            self.stop()


def _process_done(done: set[asyncio.Task[Any]], stop_task: asyncio.Task[Any]) -> None:
    for i in done:
        if i is stop_task:
            continue

        try:
            i.result()
        except asyncio.CancelledError:
            app.main.warning('Component %s has been unexpectedly cancelled.', i.get_name())
        except NotImplementedError:
            app.main.info('Component %s does not implement long-live service.', i.get_name())
        except Exception as e:
            app.main.error('Component %s has been unexpectedly failed.', i.get_name(), exc_info=e)
        else:
            app.main.info('Component %s has been stopped.', i.get_name())
