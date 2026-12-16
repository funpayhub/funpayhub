from __future__ import annotations


__all__ = ['get_funpay_component_expressions_manager']
from funpaybotengine.dispatching import (
    NewSale,
    NewReview,
    NewMessage,
    ReviewChanged,
    SaleStatusChanged,
)
from hubplatform.expressions.manager import ExpressionsManager

from .traits import FunPayReviewTrait, FunPayMessageTrait, FunPayOrderPreviewTrait
from .categories import _mgr as categories_manager
from .situations import _mgr as situations_manager
from .definitions import get_definitions_manager


_mgr = ExpressionsManager(context={})


@_mgr.traits_provider(
    lambda event: isinstance(event, NewMessage),
    name='FunPayMessageTrait provider',
)
async def funpay_message_trait(event: NewMessage) -> FunPayMessageTrait:
    return FunPayMessageTrait(message=event.message)


@_mgr.traits_provider(
    lambda event: isinstance(event, (NewSale, SaleStatusChanged)),
    name='FunPayOrderPreviewTrait provider',
)
async def funpay_order_trait(event: NewSale | SaleStatusChanged) -> FunPayOrderPreviewTrait:
    return FunPayOrderPreviewTrait(order_preview=await event.get_order_preview())


@_mgr.traits_provider(
    lambda event: isinstance(event, (NewReview, ReviewChanged)),
    name='FunPayReviewTrait provider',
)
async def funpay_review_trait(event: NewReview | ReviewChanged) -> FunPayReviewTrait:
    return FunPayReviewTrait(order_page=await event.get_order_page())


def get_funpay_component_expressions_manager() -> ExpressionsManager:
    manager = ExpressionsManager(context={})
    manager.merge_from(_mgr)
    manager.merge_from(get_definitions_manager())
    manager.merge_from(situations_manager)
    manager.merge_from(categories_manager)
    return manager
