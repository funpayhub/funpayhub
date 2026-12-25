from __future__ import annotations


__all__ = [
    'get_dispatcher_config',
    'get_handler_manager_config',
    'on_handler',
    'on_error',
    'TRAITS_KEY',
]

from typing import Any

from eventry.asyncio import DispatchingConfig, HandlerManagerConfig
from eventry.asyncio.dispatching_context import DispatchingContext

from conclave.platform.logging.loggers import expressions

lazy from ...traits import Trait


logger = expressions.routing
TRAITS_KEY = '__hubplatform_expressions_traits__'


def get_dispatcher_config() -> DispatchingConfig:
    return DispatchingConfig(
        on_handler=on_handler,
        on_error=on_error,
    )


def get_handler_manager_config() -> HandlerManagerConfig:
    return HandlerManagerConfig()


async def on_handler(ctx: DispatchingContext, handler_return: Any) -> None:
    if ctx.handler is None:
        return
    if handler_return is None:
        return

    if not isinstance(handler_return, Trait):
        logger.warning(
            'Traits provider %s returned non-Trait object (%s).',
            ctx.handler.name,
            str(type(handler_return)),
        )
        return

    traits: list[Trait] = ctx.get(TRAITS_KEY, [])
    traits.append(handler_return)


async def on_error(ctx: DispatchingContext, error: Exception) -> None:
    if ctx.handler is None:
        return

    logger.error('An error occurred in traits provider %s.', ctx.handler.name, exc_info=error)
