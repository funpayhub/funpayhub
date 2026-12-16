from __future__ import annotations

from hubplatform.telegram.ui import SessionCallbackData


class UpdateProfile(SessionCallbackData, identifier='app.fp.raiser.update_profile'):
    pass


class RerenderMenu(SessionCallbackData, identifier='app.fp.raiser.rerender'):
    pass
