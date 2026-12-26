from __future__ import annotations


__all__ = [
    'FunPayTrait',
    'FunPayOrderTrait',
    'FunPayMessageTrait',
    'FunPayReviewTrait',
]

from dataclasses import dataclass

from funpaybotengine.types import Message
from funpaybotengine.types.pages import OrderPage
from funpaybotengine.types.new_api import OrderInfo

from conclave.platform.expressions.traits import Trait


class FunPayTrait(Trait):
    pass


@dataclass(frozen=True)
class FunPayOrderTrait(FunPayTrait):
    order_info: OrderInfo


@dataclass(frozen=True)
class FunPayGoodsTrait(FunPayTrait):
    goods: tuple[str, ...]


@dataclass(frozen=True)
class FunPayMessageTrait(FunPayTrait):
    message: Message


@dataclass(frozen=True)
class FunPayReviewTrait(FunPayTrait):
    order_page: OrderPage
