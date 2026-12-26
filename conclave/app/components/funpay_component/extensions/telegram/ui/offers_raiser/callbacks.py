from __future__ import annotations

from conclave.platform.telegram.ui import SessionCallbackData


class UpdateProfileCallback(SessionCallbackData, identifier='app.fp.raiser.update_profile'):
    pass


class RerenderMenuCallback(SessionCallbackData, identifier='app.fp.raiser.rerender'):
    pass
