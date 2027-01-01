from __future__ import annotations


__all__ = [
    'GoodsError',
    'NotEnoughGoodsError',
    'GoodsSourceNotFoundError',
]

from conclave.platform.exceptions import PlatformError


class GoodsError(PlatformError):
    pass


class NotEnoughGoodsError(GoodsError):
    pass


class GoodsSourceNotFoundError(GoodsError):
    pass
