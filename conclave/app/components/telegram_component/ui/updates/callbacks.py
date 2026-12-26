from __future__ import annotations

from conclave.platform.telegram.ui import SessionCallbackData
from conclave.platform.telegram.callback_data import CallbackData


class CheckForUpdatesCallback(CallbackData, identifier='app.updates.check'):
    pass


class InstallUpdateCallback(SessionCallbackData, identifier='app.updates.install'):
    version: str


class ApplyUpdateCallback(SessionCallbackData, identifier='app.updates.apply'):
    version: str
