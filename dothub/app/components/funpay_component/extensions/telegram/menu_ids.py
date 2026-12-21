from __future__ import annotations


__all__ = ['MenuIDs']


class AutoDeliveryMenuIDs:
    bind_source_list_menu = 'app:funpay_component:auto_delivery.bind_sources_list'


class AutoResponseMenuIDs:
    add_rule_menu = 'app:funpay_componant:auto_response.add_rule'


class ReviewMenuIDs:
    review_notification_menu = 'app:funpay_component:review_notification'
    refund_menu = 'app:funpay_component:telegram_extension:review:refund'
    enter_review_reply = 'app:funpay_component:telegram_extension:review:enter_review_reply'
    enter_review_chat_reply = (
        'app:funpay_component:telegram_extension:review:enter_review_chat_reply'
    )


class NewSaleMenuIDs:
    new_sale_notification = 'app:funpay_component:telegram_extension:new_sale:notification'


class FirstResponseCacheMenuIDs:
    chats_list = 'app:funpay_component:telegram_extension:first_response_cache:chats_list'
    chat = 'app:funpay_component:telegram_extension:first_response_cache:chat'
    chat_input = 'app:funpay_component:telegram_extension:first_response_cache:chat_input'


class OffersRaiserMenuIDs:
    main = 'app:funpay_component:telegram_extension:offers_raiser:main'


class OfferOverridesMenuIDs:
    add_offer_menu = 'app:funpay_component:telegram_extension:offer_overrides:add_offer'


class ComponentMenuIDs:
    main = 'app:funpay_component:telegram_extension:component:main'


class MenuIDs:
    component = ComponentMenuIDs
    auto_delivery = AutoDeliveryMenuIDs
    auto_response = AutoResponseMenuIDs
    review = ReviewMenuIDs
    new_sale = NewSaleMenuIDs
    first_response_cache = FirstResponseCacheMenuIDs
    offers_raiser = OffersRaiserMenuIDs
    offer_overrides = OfferOverridesMenuIDs
