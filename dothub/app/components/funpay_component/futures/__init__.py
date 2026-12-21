"""Futures that handlers put into events, so that other handlers can await their results."""

from __future__ import annotations


__all__ = [
    'EVENTS_FUTURES',
    'FutureKey',
    'HandlersFuturesKeys',
    'futures_middleware',
]

from .keys import FutureKey, HandlersFuturesKeys
from .middleware import EVENTS_FUTURES, futures_middleware
