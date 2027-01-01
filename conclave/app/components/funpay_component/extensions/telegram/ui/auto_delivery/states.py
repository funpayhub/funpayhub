from __future__ import annotations

from dataclasses import dataclass

from conclave.platform.telegram.fsm import State


@dataclass
class BindingGoodsSourceState(
    State,
    identifier='app-funpay_component-telegram_extension-auto_delivery-binding_goods_source',
):
    rule: str
    open_session: str | None = None
    delete_session: str | None = None
