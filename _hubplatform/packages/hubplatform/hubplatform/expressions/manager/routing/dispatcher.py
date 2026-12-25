from __future__ import annotations


__all__ = ['ExpressionsManagerDispatcher']

from typing import Any, Mapping

from eventry.asyncio import Router, Dispatcher

from .config import get_dispatcher_config


class ExpressionsManagerDispatcher(Dispatcher):
    def __init__(
        self,
        router: Router[Any] | None = None,
        event_context: Mapping[str, Any] | None = None,
    ) -> None:
        super().__init__(
            router=router,
            event_context=event_context,
            config=get_dispatcher_config(),
        )
