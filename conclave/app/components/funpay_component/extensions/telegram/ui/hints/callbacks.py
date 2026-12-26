from __future__ import annotations

from conclave.platform.telegram.callback_data import CallbackData


class HideHintCallback(CallbackData, identifier='app.fp.hide_hint'):
    node_id: str
    """ID of the toggle in the hints section."""
