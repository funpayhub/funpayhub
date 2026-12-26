from __future__ import annotations

from conclave.platform.telegram.ui import SessionCallbackData


class UpdateProfileCallback(SessionCallbackData, identifier='app.fp.component.update_profile'):
    pass
