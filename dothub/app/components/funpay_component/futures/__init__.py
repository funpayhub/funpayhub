"""Futures that handlers put into events, so that other handlers can await their results."""

from __future__ import annotations


__all__ = [
    'EVENTS_FUTURES',
    'FutureKey',
    'HandlersFuturesKeys',
    'futures_middleware',
    'resolve_futures',
]

from .keys import FutureKey, HandlersFuturesKeys
from .utils import resolve_futures
from .middleware import EVENTS_FUTURES, futures_middleware
