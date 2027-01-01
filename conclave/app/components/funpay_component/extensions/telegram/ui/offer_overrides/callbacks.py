from __future__ import annotations


__all__ = [
    'AddOfferOverrideCallback',
    'OpenAddOfferOverrideMenuCallback',
]

from conclave.platform.telegram.ui import SessionCallbackData


class OpenAddOfferOverrideMenuCallback(
    SessionCallbackData,
    identifier='app-funpay_component-telegram_extension-offer_overrides-open_add_offer_override',
):
    node_path: list[str]


class AddOfferOverrideCallback(
    SessionCallbackData,
    identifier='app-funpay_component-telegram_extension-offer_overrides-add_offer_override',
):
    node_path: list[str]
    offer_id: str | None = None
    offer_name: str | None = None
