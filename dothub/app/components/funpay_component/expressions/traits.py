from __future__ import annotations


__all__ = [
    'FunPayTrait',
    'FunPayOrderPreviewTrait',
    'FunPayMessageTrait',
    'FunPayReviewTrait',
]

from dataclasses import dataclass

from funpaybotengine.types import Message, OrderPreview
from funpaybotengine.types.pages import OrderPage
from hubplatform.expressions.traits import Trait


class FunPayTrait(Trait):
    pass


@dataclass(frozen=True)
class FunPayOrderPreviewTrait(FunPayTrait):
    order_preview: OrderPreview


@dataclass(frozen=True)
class FunPayMessageTrait(FunPayTrait):
    message: Message


@dataclass(frozen=True)
class FunPayReviewTrait(FunPayTrait):
    order_page: OrderPage
