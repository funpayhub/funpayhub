from __future__ import annotations

from conclave.platform.telegram.ui import SessionCallbackData


class UpdateProfileCallback(
    SessionCallbackData,
    identifier='app-funpay_component-telegram_extension-offers_raiser-update_profile',
):
    pass


class RerenderMenuCallback(
    SessionCallbackData,
    identifier='app-funpay_component-telegram_extension-offers_raiser-rerender',
):
    pass
