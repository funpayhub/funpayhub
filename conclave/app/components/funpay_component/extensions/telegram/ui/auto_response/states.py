from __future__ import annotations

from dataclasses import dataclass

from conclave.platform.telegram.fsm import State


@dataclass
class AddingAutoResponseRuleState(
    State,
    identifier='app-funpay_component-telegram_extension-auto_response-adding_rule',
):
    session_id: str
    from_session_id: str
