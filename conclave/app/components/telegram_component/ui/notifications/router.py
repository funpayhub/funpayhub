from __future__ import annotations

from aiogram.types import CallbackQuery as Query

from conclave.platform.telegram import Router
from conclave.platform.telegram.ui import UIManager

from conclave.app.components.telegram_component.properties import TelegramProperties

from .callbacks import ToggleNotificationsChannelCallback, BulkChangeNotificationsCategoryCallback


router = Router(name='app-telegram_component-ui-notifications')


@router.callback_query(
    ToggleNotificationsChannelCallback.filter(),
)
async def toggle_notifications_channel(
    q: Query,
    telegram_properties: TelegramProperties,
    cbd: ToggleNotificationsChannelCallback,
    telegram_ui_manager: UIManager,
) -> None:
    channel = telegram_properties.notifications.get_channel(cbd.channel_path)
    chat_id, thread_id = q.message.chat.id, q.message.message_thread_id
    if channel.has_chat(chat_id, thread_id):
        await channel.remove_chat(chat_id, thread_id)
    else:
        await channel.add_chat(chat_id, thread_id)

    await telegram_ui_manager.rerender_session(cbd.session_id, trigger=q)
    await q.answer()


@router.callback_query(
    BulkChangeNotificationsCategoryCallback.filter(),
)
async def bulk_toggle_notifications_category(
    q: Query,
    telegram_properties: TelegramProperties,
    cbd: BulkChangeNotificationsCategoryCallback,
    telegram_ui_manager: UIManager,
):
    category = telegram_properties.notifications.get_category(cbd.category_path)
    chat_id, thread_id = q.message.chat.id, q.message.message_thread_id

    for channel in category.channels(recursive=True):
        if cbd.enable:
            await channel.add_chat(chat_id, thread_id, save=False)
        else:
            await channel.remove_chat(chat_id, thread_id, save=False)

    await telegram_properties.notifications.save()
    await telegram_ui_manager.rerender_session(cbd.session_id, trigger=q)
    await q.answer()
