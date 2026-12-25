from __future__ import annotations


__all__ = ['get_definitions_manager']

from conclave.platform.expressions.manager import ExpressionsManager

from .order import _mgr as order_manager
from .review import _mgr as review_manager
from .general import _mgr as general_manager


def get_definitions_manager() -> ExpressionsManager:
    manager = ExpressionsManager({})
    manager.merge_from(general_manager)
    manager.merge_from(review_manager)
    manager.merge_from(order_manager)
    return manager
