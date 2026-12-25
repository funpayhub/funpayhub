from __future__ import annotations


__all__ = ['get_app_expressions_manager']

from typing import Any
from collections.abc import Mapping

from conclave.platform.expressions.manager import ExpressionsManager

from .categories import get_categories_manager
from .definitions import get_definitions_manager


def get_app_expressions_manager(context: Mapping[str, Any] | None = None) -> ExpressionsManager:
    mgr = ExpressionsManager(context=context)
    mgr.merge_from(get_categories_manager())
    mgr.merge_from(get_definitions_manager())
    return mgr
