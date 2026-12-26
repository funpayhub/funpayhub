from __future__ import annotations


__all__ = ['ExpressionsManagerRouter']

from eventry.asyncio import Router, HandlerManager

from .config import get_handler_manager_config


class ExpressionsManagerRouter(Router):
    def __init__(self, name: str | None = None) -> None:
        super().__init__(name=name or '')
        self.trait = self.add_handler_manager(
            HandlerManager(name='trait', event_filter=None, config=get_handler_manager_config()),
        )
