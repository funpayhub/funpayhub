from __future__ import annotations

from dataclasses import dataclass

from conclave.platform.telegram.fsm import State


@dataclass
class ChangingMenuPageState(State, identifier='hubplatform.basic_ui.changing_menu_page'):
    changing_in_session_id: str
    state_session: str
