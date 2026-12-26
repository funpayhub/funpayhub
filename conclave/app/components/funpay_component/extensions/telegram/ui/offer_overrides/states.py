from __future__ import annotations


__all__ = ['AddingOfferOverrideState']

from dataclasses import dataclass

from conclave.platform.telegram.fsm import State


@dataclass
class AddingOfferOverrideState(
    State,
    identifier='app:funpay_component:telegram_extension:offer_overrides:adding_offer',
):
    node_path: list[str]
    session_id: str
    from_session_id: str
