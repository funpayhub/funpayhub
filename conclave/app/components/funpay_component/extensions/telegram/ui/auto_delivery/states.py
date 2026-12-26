from __future__ import annotations

from dataclasses import dataclass

from conclave.platform.telegram.fsm import State


@dataclass
class BindingGoodsSourceState(State, identifier='fph:binding_goods_source'):
    rule: str
    open_session: str | None = None
    delete_session: str | None = None
