from __future__ import annotations


__all__ = ['get_funpay_component_expressions_manager']
from funpaybotengine.dispatching import (
    NewSale,
    NewReview,
    NewMessage,
    ReviewEvent,
    ReviewChanged,
    OrderRelatedEvent,
    SaleStatusChanged,
)

from conclave.platform.expressions.manager import ExpressionsManager

lazy from conclave.app.components.funpay_component.futures.keys import AutoDelivery

from .traits import FunPayGoodsTrait, FunPayOrderTrait, FunPayReviewTrait, FunPayMessageTrait
from .categories import _mgr as categories_manager
from .situations import _mgr as situations_manager
from .definitions import get_definitions_manager


_mgr = ExpressionsManager(context={})


@_mgr.traits_provider(
    lambda event: isinstance(event, NewMessage),
    name='app-funpay_component-expressions-message_trait',
)
async def funpay_message_trait(event: NewMessage) -> FunPayMessageTrait:
    return FunPayMessageTrait(message=event.message)


@_mgr.traits_provider(
    lambda event: isinstance(event, OrderRelatedEvent),
    name='app-funpay_component-expressions-order_trait',
)
async def funpay_order_trait(event: NewSale | SaleStatusChanged) -> FunPayOrderTrait:
    return FunPayOrderTrait(order_info=await event.get_order_info())


@_mgr.traits_provider(
    lambda event: isinstance(event, ReviewEvent),
    name='app-funpay_component-expressions-review_trait',
)
async def funpay_review_trait(event: NewReview | ReviewChanged) -> FunPayReviewTrait:
    return FunPayReviewTrait(order_info=await event.get_order_info())


@_mgr.traits_provider(
    lambda event: isinstance(event, NewSale),
    name='app-funpay_component-expressions-goods_trait',
)
async def funpay_goods_trait(event: NewSale) -> FunPayGoodsTrait:
    future = AutoDelivery.goods.get(event)
    if not future.done():
        return FunPayGoodsTrait(goods=())
    try:
        goods = future.result()
    except Exception:
        return FunPayGoodsTrait(goods=())
    return FunPayGoodsTrait(goods=tuple(goods) if goods else ())


def get_funpay_component_expressions_manager() -> ExpressionsManager:
    manager = ExpressionsManager(context={})
    manager.merge_from(_mgr)
    manager.merge_from(get_definitions_manager())
    manager.merge_from(situations_manager)
    manager.merge_from(categories_manager)
    return manager
