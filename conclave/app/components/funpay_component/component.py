from __future__ import annotations


__all__ = [
    'FunPayComponent',
]

import os
import asyncio
from enum import Enum, auto
from types import MappingProxyType
from importlib.resources import files

from funpaybotengine import Bot, Router, Dispatcher
from funpaybotengine.runner import RunnerConfig
from funpaybotengine.exceptions import UnauthenticatedError
from funpaybotengine.types.pages import ProfilePage
from funpaybotengine.runner.config import Backoff, always_retry_hook

from conclave.loggers import funpay_component as logger

from conclave.platform.app import App
from conclave.platform.i18n import i, _locale_sources
from conclave.platform.app.context import AppContext
from conclave.platform.app.dispatching import Dispatcher as ComponentDispatcher
from conclave.platform.app.app_component import AppComponent

from .futures import futures_middleware
from .session import FPBESession
from .extensions import make_telegram_extension
from .properties import FunPayProperties
from .dispatching import (
    BotStartedEvent,
    BotStoppedEvent,
    ComponentRouter,
    ComponentStopEvent,
    ComponentStartEvent,
    ProfileUpdatedEvent,
    FunPayComponentEvent,
)
from .expressions import get_funpay_component_expressions_manager
from .offers_raiser import OffersRaiser
from .images_storage import ImagesStorage, JSONImagesStorage
from .greetings_cache import GreetingsCache
from .bot_routers.on_review import router as on_review_bot_router
from .bot_routers.on_new_sale import router as on_new_sale_bot_router
from .bot_routers.on_new_message import router as on_new_message_bot_router
from .app_routers.on_param_change import router as on_param_change_app_router
from .component_routers.offers_raiser import router as offers_raiser_component_router
from .bot_routers.on_order_confirmation import router as on_order_bot_router


class FunPayComponentState(Enum):
    INIT = auto()
    READY = auto()
    RUNNING = auto()


class FunPayBotState(Enum):
    INIT = auto()
    READY = auto()
    STARTING = auto()
    RUNNING = auto()
    NOT_AUTHENTICATED = auto()
    GOLDEN_KEY_CHECK_FAILED = auto()


async def _retry_unless_unauthenticated(error: Exception, backoff: Backoff, /) -> bool:
    """Waits and returns ``True``, or returns ``False`` at once if the golden key is invalid."""
    if isinstance(error, UnauthenticatedError):
        return False
    return await always_retry_hook(error, backoff)


class FunPayComponent(AppComponent):
    def __init__(
        self,
        properties: FunPayProperties,
        *,
        first_response_cache: GreetingsCache | None = None,
        images_storage: ImagesStorage | None = None,
    ) -> None:
        super().__init__()
        self._properties = properties
        self._session = FPBESession(
            proxy=os.environ.get(
                'CONCLAVE_FUNPAY_PROXY',
                self._properties.bot_properties.proxy.value or None,
            ),
        )
        self._bot = Bot(
            golden_key=os.environ.get(
                'CONCLAVE_FUNPAY_GOLDENKEY',
                self._properties.bot_properties.golden_key.value,
            ),
            session=self._session,
        )
        self._bot_router = Router(name='app-funpay_component-root')
        self._bot_router.outer_middleware.register_middleware(futures_middleware)
        self._dispatcher = Dispatcher(self._bot_router)
        self._component_state = FunPayComponentState.INIT
        self._bot_state = FunPayBotState.INIT
        self._bot_task: asyncio.Task[None] | None = None
        self._stop_signal = asyncio.Event()
        self._stopped_signal = asyncio.Event()
        self._stopped_signal.set()
        self._first_response_cache = (
            first_response_cache
            if first_response_cache is not None
            else GreetingsCache('storage/funpay_component/greetings_cache.db')
        )
        self._images_storage = (
            images_storage
            if images_storage is not None
            else JSONImagesStorage(
                'storage/funpay_component/images.json',
            )
        )
        self._profile: ProfilePage | None = None
        self._component_router = ComponentRouter(name='app-funpay_component-component_root')
        self._component_dispatcher = ComponentDispatcher(router=self._component_router)
        self._offers_raiser = OffersRaiser(self._bot, self._component_dispatcher)

        self._bot_router.attach_router(on_new_message_bot_router)
        self._bot_router.attach_router(on_review_bot_router)
        self._bot_router.attach_router(on_order_bot_router)
        self._bot_router.attach_router(on_new_sale_bot_router)
        self._component_router.attach_router(offers_raiser_component_router)

    async def setup(self, app: App) -> None:
        if self._component_state is not FunPayComponentState.INIT:
            return

        logger.info(i('app-funpay_component-logs-setting_up_component', 'Setting up component...'))
        logger.info(
            i('app-funpay_component-logs-setting_up_properties', 'Setting up properties...'),
        )
        app.properties.attach_node(self._properties)

        logger.info(
            i('app-funpay_component-logs-loading_greetings_cache', 'Loading greetings cache...'),
        )
        await self._first_response_cache.load()

        logger.info(i('app-funpay_component-logs-setting_up_context', 'Setting up context...'))
        self._setup_context(app.app_context)
        self._dispatcher._event_context = app.app_context
        self._dispatcher._event_context_proxy = MappingProxyType(self._dispatcher._event_context)
        self._component_dispatcher._event_context = app.app_context
        self._component_dispatcher._event_context_proxy = MappingProxyType(
            self._component_dispatcher._event_context,
        )

        logger.info(
            i('app-funpay_component-logs-setting_up_handlers', 'Setting up app event handlers...'),
        )
        app.router.attach_router(on_param_change_app_router)

        logger.info(
            i('app-funpay_component-logs-setting_up_expressions', 'Setting up expressions...'),
        )
        component_manager = get_funpay_component_expressions_manager()
        app.expressions_manager.merge_from(component_manager)

        logger.info(
            i('app-funpay_component-logs-setting_up_telegram', 'Loading telegram extension...'),
        )
        app.add_component_extension('app-telegram_component', make_telegram_extension(self))

        # todo: fix
        for source in _locale_sources(files('conclave.app.components.telegram_component')):
            app.translator.add_translations(source)

        logger.info(i('app-funpay_component-logs-checking_golden_key', 'Checking golden_key...'))
        await self._check_golden_key()
        self._component_state = FunPayComponentState.READY

    def _setup_context(self, ctx: AppContext) -> None:
        name = self.component_name
        ctx.provide(name, 'funpay', self)
        ctx.provide(name, 'funpay_component', self)
        ctx.provide(name, 'funpay_props', self._properties)
        ctx.provide(name, 'funpay_properties', self._properties)
        ctx.provide(name, 'funpay_bot', self._bot)
        ctx.provide(name, 'funpay_dispatcher', self._dispatcher)
        ctx.provide(name, 'funpay_router', self._bot_router)
        ctx.provide(name, 'first_response_cache', self._first_response_cache)
        ctx.provide(name, 'funpay_component_router', self._component_router)
        ctx.provide(name, 'funpay_component_dispatcher', self._component_dispatcher)
        ctx.provide(name, 'offers_raiser', self._offers_raiser)
        ctx.provide(name, 'funpay_images_storage', self._images_storage)

    async def _check_golden_key(self) -> None:
        try:
            await self._bot.update()
        except UnauthenticatedError:
            logger.warning(
                i(
                    'app-funpay_component-logs-invalid_golden_key',
                    'Auth failed: invalid golden key.',
                ),
            )
            self._bot_state = FunPayBotState.NOT_AUTHENTICATED
            return
        except Exception:
            logger.error(
                i(
                    'app-funpay_component-logs-error_while_checking_golden_key',
                    'An error occurred while checking golden key.',
                ),
                exc_info=True,
            )
            self._bot_state = FunPayBotState.GOLDEN_KEY_CHECK_FAILED
            return

        if self._bot.userid == -1:
            logger.warning(
                i(
                    'app-funpay_component-logs-invalid_golden_key',
                    'Auth failed: invalid golden key.',
                ),
            )
            self._bot_state = FunPayBotState.NOT_AUTHENTICATED
            return

        logger.info(
            i('app-funpay_component-logs-fp_auth_succeeded', 'FunPay successfully authenticated!'),
        )
        logger.info(i('app-funpay_component-logs-fp_auth_userid', 'User ID: %d'), self._bot.userid)
        logger.info(
            i('app-funpay_component-logs-fp_auth_username', 'Username: %s'),
            self._bot.username,
        )
        logger.info(i('app-funpay_component-logs-locale', 'Locale: %s'), self._bot.locale.name)
        self._bot_state = FunPayBotState.READY

    async def _start_bot(self) -> None:
        try:
            await self._bot.listen_events(
                self._dispatcher,
                config=RunnerConfig(on_error=_retry_unless_unauthenticated),
            )
        except Exception:
            logger.error(
                i(
                    'app-funpay_component-logs-bot_stopped_with_error',
                    'FunPay bot stopped with an error.',
                ),
                exc_info=True,
            )
        finally:
            self._bot_task = None
            self._bot_state = FunPayBotState.READY
            self._profile = None
            await self.propagate_event(BotStoppedEvent())

    async def start_bot(self) -> None:
        if self._bot_state in (FunPayBotState.RUNNING, FunPayBotState.STARTING):
            return

        if self._bot_state is not FunPayBotState.READY:
            self._bot_state = FunPayBotState.STARTING
            await self._check_golden_key()
        if self._bot_state is not FunPayBotState.READY:
            logger.warning(i('app-funpay_component-logs-bot_not_ready', 'FunPay bot not ready.'))
            return

        self._bot_state = FunPayBotState.RUNNING
        self._bot_task = asyncio.create_task(
            self._start_bot(),
            name='app-funpay_component-bot',
            eager_start=True,
        )
        await self.propagate_event(BotStartedEvent())

    async def stop_bot(self) -> None:
        task = self._bot_task
        if task is None or task.done():
            return

        await self._bot.stop_listening()
        await asyncio.wait([task])

    async def restart_bot(self) -> None:
        await self.stop_bot()
        await self.start_bot()

    async def run(self) -> None:
        if self._component_state is not FunPayComponentState.READY:
            logger.warning(
                i(
                    'app-funpay_component-logs-cant_start_component_not_ready',
                    'Cannot start FunPay component: not ready.',
                ),
            )
            return

        self._stop_signal.clear()
        self._stopped_signal.clear()
        self._component_state = FunPayComponentState.RUNNING
        try:
            await self.propagate_event(ComponentStartEvent())
            await self.start_bot()
            await self._stop_signal.wait()
            await self.stop_bot()
        finally:
            await self.propagate_event(ComponentStopEvent())
            await self._first_response_cache.close()
            self._component_state = FunPayComponentState.READY
            self._stopped_signal.set()

    def stop(self) -> None:
        self._stop_signal.set()

    async def wait_stop(self) -> None:
        await self._stopped_signal.wait()

    async def profile(self, update: bool = False, propagate_event: bool = True) -> ProfilePage:
        if self._profile is not None and not update:
            return self._profile

        if not self._bot.initialized:
            await self._bot.update()
        self._profile = await self._bot.get_profile_page(self._bot.userid)
        if propagate_event:
            await self.propagate_event(ProfileUpdatedEvent(profile=self._profile))
        return self._profile

    async def propagate_event(self, event: FunPayComponentEvent) -> None:
        await self._component_dispatcher.propagate_event(event)

    @property
    def component_state(self) -> FunPayComponentState:
        return self._component_state

    @property
    def bot_state(self) -> FunPayBotState:
        return self._bot_state

    @property
    def component_name(self) -> str:
        return 'app-funpay_component'

    @property
    def session(self) -> FPBESession:
        return self._session

    @property
    def bot(self) -> Bot:
        return self._bot

    @property
    def dispatcher(self) -> Dispatcher:
        return self._dispatcher

    @property
    def bot_router(self) -> Router:
        return self._bot_router

    @property
    def component_router(self) -> ComponentRouter:
        return self._component_router

    @property
    def properties(self) -> FunPayProperties:
        return self._properties

    @property
    def first_response_cache(self) -> GreetingsCache:
        return self._first_response_cache

    @property
    def component_dispatcher(self) -> ComponentDispatcher:
        return self._component_dispatcher

    @property
    def offers_raiser(self) -> OffersRaiser:
        return self._offers_raiser

    async def is_sent_through_app(self, message_id: int) -> bool:
        return False  # todo

    async def mark_message_as_sent_through_app(self, *message_id: int) -> None: ...

    async def unmark_message_as_sent_through_app(self, *message_id: int) -> None: ...

    async def is_automatic_message(self, message_id: int) -> bool:
        return False  # todo

    async def mark_message_as_automatic(self, *message_id: int) -> None: ...

    async def unmark_message_as_automatic(self, *message_id: int) -> None: ...
