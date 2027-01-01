from __future__ import annotations

from conclave.platform.telegram.callback_data import CallbackData


class StopAppCallback(CallbackData, identifier='app-telegram_component-ui-main_menu-stop_app'):
    """Stops the app with ``exit_code``, which tells the launcher what to do next."""

    exit_code: int
