from __future__ import annotations


__all__ = ['ExtensionMenuIDs']

from .review.menu_ids import ReviewMenuIDs
from .new_sale.menu_ids import NewSaleMenuIDs
from .component.menu_ids import ComponentMenuIDs
from .new_message.menu_ids import NewFunPayMessageUIMenuIDs
from .auto_delivery.menu_ids import AutoDeliveryMenuIDs
from .auto_response.menu_ids import AutoResponseMenuIDs
from .offers_raiser.menu_ids import OffersRaiserMenuIDs
from .offer_overrides.menu_ids import OfferOverridesMenuIDs
from .first_response_cache.menu_ids import FirstResponseCacheMenuIDs


class ExtensionMenuIDs:
    component = ComponentMenuIDs
    auto_delivery = AutoDeliveryMenuIDs
    auto_response = AutoResponseMenuIDs
    review = ReviewMenuIDs
    new_sale = NewSaleMenuIDs
    first_response_cache = FirstResponseCacheMenuIDs
    offers_raiser = OffersRaiserMenuIDs
    offer_overrides = OfferOverridesMenuIDs
    new_message = NewFunPayMessageUIMenuIDs
