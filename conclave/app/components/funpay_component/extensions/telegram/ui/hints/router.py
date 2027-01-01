from __future__ import annotations

from aiogram.types import CallbackQuery as Query

from conclave.platform.telegram import Router

lazy from conclave.app.components.telegram_component import TelegramProperties

from .callbacks import HideHintCallback


router = Router(name='app-funpay_component-telegram_extension-hints')


_notification_types = {
    'new_message': 'о новых сообщениях',
    'new_sale': 'о новых заказах',
    'new_review': 'о новых отзывах',
}


@router.callback_query(HideHintCallback.filter())
async def hide_hint(
    q: Query,
    telegram_properties: TelegramProperties,
    cbd: HideHintCallback,
) -> None:
    notification_type = _notification_types.get(cbd.node_id)
    if notification_type is None:
        await q.answer()
        return

    await telegram_properties.get_parameter(
        ['appearance', 'funpay_component_notification_hints', cbd.node_id],
    ).set_value(False)
    await q.answer(f'Подсказки больше не будут показываться в уведомлениях {notification_type}.')
