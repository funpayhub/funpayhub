from __future__ import annotations


__all__ = [
    'OpenMenuCallback',
    'ChangePageToCallback',
    'GoBackCallback',
    'ClearStateCallback',
    'ChangePageManuallyCallback',
    'ToggleConfirmationCallback',
    'DummyCallback',
]

from pydantic import Field, JsonValue

from conclave.platform.telegram.callback_data import CallbackData
from conclave.platform.telegram.ui.session_callback_data import SessionCallbackData


class OpenMenuCallback(SessionCallbackData, identifier='app-telegram_component-ui-open_menu'):
    menu_id: str
    keyboard_page: int = 0
    text_page: dict[str, int] = Field(default_factory=dict)
    context: dict[str, JsonValue]
    new_message: bool = False
    move_to_history: bool = True


class ChangePageToCallback(
    SessionCallbackData,
    identifier='app-telegram_component-ui-change_page_to',
):
    keyboard_page: int | None = None
    text_page: dict[str, int] | None = None


class ChangePageManuallyCallback(
    SessionCallbackData,
    identifier='app-telegram_component-ui-change_page_manually',
):
    max_pages: int | None = None


class GoBackCallback(SessionCallbackData, identifier='app-telegram_component-ui-go_back'):
    pass


class ClearStateCallback(CallbackData, identifier='app-telegram_component-ui-clear_state'):
    open_session_id: str | None = None


class DummyCallback(CallbackData, identifier='app-telegram_component-ui-dummy'):
    pass


class ToggleConfirmationCallback(
    SessionCallbackData,
    identifier='app-telegram_component-ui-toggle_confirmation',
):
    confirmation_id: str
