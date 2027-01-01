from __future__ import annotations


__all__ = [
    'ToggleNotificationsChannelCallback',
    'BulkChangeNotificationsCategoryCallback',
]

from conclave.platform.telegram.ui import SessionCallbackData


class ToggleNotificationsChannelCallback(
    SessionCallbackData,
    identifier='app-telegram_component-ui-notifications-toggle_notifications',
):
    channel_path: list[str]


class BulkChangeNotificationsCategoryCallback(
    SessionCallbackData,
    identifier='app-telegram_component-ui-notifications-bulk_toggle_notifications',
):
    category_path: list[str]
    enable: bool
