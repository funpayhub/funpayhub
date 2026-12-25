from __future__ import annotations

from conclave.platform.telegram.ui import SessionCallbackData


class UpdateProfile(SessionCallbackData, identifier='app.fp.component.update_profile'):
    pass
