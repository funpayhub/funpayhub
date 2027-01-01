from __future__ import annotations

from conclave.platform.telegram.ui import SessionCallbackData
from conclave.platform.telegram.callback_data import CallbackData


class CheckForUpdatesCallback(CallbackData, identifier='app-telegram_component-ui-updates-check'):
    pass


class InstallUpdateCallback(
    SessionCallbackData,
    identifier='app-telegram_component-ui-updates-install',
):
    version: str


class ApplyUpdateCallback(
    SessionCallbackData,
    identifier='app-telegram_component-ui-updates-apply',
):
    version: str
