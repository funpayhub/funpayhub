from __future__ import annotations


__all__ = ['get_definitions_manager']

from conclave.platform.expressions.manager import ExpressionsManager

from .math import _mgr as _math_mgr
from .text import _mgr as _text_mgr
from .other import _mgr as _other_mgr


def get_definitions_manager() -> ExpressionsManager:
    mgr = ExpressionsManager()
    mgr.merge_from(_text_mgr)
    mgr.merge_from(_math_mgr)
    mgr.merge_from(_other_mgr)
    return mgr
