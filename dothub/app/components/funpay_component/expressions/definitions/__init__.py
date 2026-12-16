from __future__ import annotations


__all__ = ['get_definitions_manager']

from hubplatform.expressions.manager import ExpressionsManager

from .general import _mgr as general_manager


def get_definitions_manager() -> ExpressionsManager:
    manager = ExpressionsManager({})
    manager.merge_from(general_manager)
    return manager
