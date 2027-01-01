from __future__ import annotations


__all__ = [
    'registry',
]

from conclave.platform.i18n import i
from conclave.platform.telegram.ui import (
    Button,
    MenuSpec,
    UIRegistry,
    MenuContext,
    MenuBuildContext,
    MenuBuildingSpec,
    KeyboardBlockSpec,
)

from conclave.app.components.telegram_component.properties import TelegramProperties

from .menu_ids import NotificationsUIMenuIDs
from .callbacks import ToggleNotificationsChannelCallback, BulkChangeNotificationsCategoryCallback
from ..general.callbacks import OpenMenuCallback
from ..general.finalizers import StripAndNavigationFinalizer


registry = UIRegistry()


class NotificationsMenuContext(MenuContext):
    category_path: list[str]


@registry.add_menu_builder(
    menu_id=NotificationsUIMenuIDs.current_chat_notifications,
    context_type=NotificationsMenuContext,
)
async def build_curr_chat_notifications_menu(
    ctx: MenuBuildContext[NotificationsMenuContext],
    telegram_properties: TelegramProperties,
) -> MenuBuildingSpec:
    menu = MenuSpec()
    notification_properties = telegram_properties.notifications
    category = notification_properties.get_category(ctx.context.category_path)
    chat_id, thread_id = ctx.environment.chat_id, ctx.environment.thread_id

    menu.header_text = i(
        f'<h1>Уведомления в текущем чате (<code>{chat_id}.{thread_id}</code>)</h1>',
    )

    for channel in category.channels():
        menu.main_keyboard.append(
            KeyboardBlockSpec.callback_button(
                block_id=f'app-telegram_component-ui-notifications-toggle_notification_channel-{channel.id}',
                text=channel.name,
                callback_data=ToggleNotificationsChannelCallback(
                    channel_path=list(channel.get_notifications_path()),
                ),
                style='success' if channel.has_chat(chat_id, thread_id) else 'danger',
            ),
        )

    for subcategory in category.subcategories():
        menu.main_keyboard.append(
            KeyboardBlockSpec.callback_button(
                block_id=f'app-telegram_component-ui-notifications-open_notifications_category-{subcategory.get_notifications_path()}',
                text=subcategory.name,
                callback_data=OpenMenuCallback(
                    menu_id=NotificationsUIMenuIDs.current_chat_notifications,
                    context=NotificationsMenuContext(
                        category_path=subcategory.get_notifications_path(),
                    ).dump(),
                ),
            ),
        )

    menu.footer_keyboard.append(
        KeyboardBlockSpec.prerendered_block(
            block_id='app-telegram_component-ui-notifications-bulk_toggle_notifications',
            block=[
                Button(
                    button_id='app-telegram_component-ui-notifications-bulk_toggle_notifications-enable',
                    text=i('Включить всё'),
                    callback_data=BulkChangeNotificationsCategoryCallback(
                        category_path=ctx.context.category_path,
                        enable=True,
                    ),
                    style='success',
                ),
                Button(
                    button_id='app-telegram_component-ui-notifications-bulk_toggle_notifications-disable',
                    text=i('Выключить всё'),
                    callback_data=BulkChangeNotificationsCategoryCallback(
                        category_path=ctx.context.category_path,
                        enable=False,
                    ),
                    style='danger',
                ),
            ],
        ),
    )

    return MenuBuildingSpec(menu=menu, finalizer=StripAndNavigationFinalizer())
