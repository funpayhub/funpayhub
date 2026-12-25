from __future__ import annotations


__all__ = [
    'AddOfferOverride',
    'OpenAddOfferOverrideMenu',
]

from conclave.platform.telegram.ui import SessionCallbackData


class OpenAddOfferOverrideMenu(SessionCallbackData, identifier='app.fp.open_add_offer_override'):
    node_path: list[str]


class AddOfferOverride(SessionCallbackData, identifier='app.fp.add_offer_override'):
    node_path: list[str]
    offer_id: str | None = None
    offer_name: str | None = None
