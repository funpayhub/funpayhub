from __future__ import annotations

from typing import Literal

from pydantic import Field

from conclave.platform.telegram.ui.session_callback_data import (
    SessionCallbackData,
    session_id_from_context,
)


class NextValueCallback(
    SessionCallbackData,
    identifier='app-telegram_component-ui-properties-next_value',
):
    node_path: list[str]


class ManualValueInputCallback(
    SessionCallbackData,
    identifier='app-telegram_component-ui-properties-manual_value_input',
):
    node_path: list[str]
    open_next_session_id: str = Field(default_factory=session_id_from_context)


class ListActionCallback(
    SessionCallbackData,
    identifier='app-telegram_component-ui-properties-list_action',
):
    node_path: list[str]
    selected: set[int] = Field(default_factory=set)
    action: Literal['move_up', 'move_down', 'remove']


class InsertItemsInListCallback(
    SessionCallbackData,
    identifier='app-telegram_component-ui-properties-add_list_item',
):
    node_path: list[str]
    index: int | None = None
    before: bool = False
    open_session_id: str = Field(default_factory=session_id_from_context)


class RemoveNodeCallback(
    SessionCallbackData,
    identifier='app-telegram_component-ui-properties-remove_node',
):
    node_path: list[str]
