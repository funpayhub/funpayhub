from __future__ import annotations


__all__ = ['HINT_TEXT', 'hint_html']

from typing import TYPE_CHECKING

from conclave.platform.telegram.ui import Button

from .callbacks import HideHintCallback


if TYPE_CHECKING:
    from conclave.app.components.telegram_component import TelegramProperties


HINT_TEXT = (
    '💡 Свайпни влево (на ПК: правый клик → «Ответить») и напиши текст. Он уйдёт в чат FunPay.'
)


def hint_html(telegram_properties: TelegramProperties, node_id: str) -> str | None:
    """Returns the hint line with the hide button.

    Returns ``None`` if the hint is off for this type of notifications.
    """
    path = ['appearance', 'funpay_component_notification_hints', node_id]
    if not telegram_properties.get_parameter(path).value:
        return None

    button = Button(
        button_id='app-funpay_component-telegram_extension-hints-hide_hint',
        text='Скрыть',
        callback_data=HideHintCallback(node_id=node_id),
        hash=False,
    )
    return f'<i>{HINT_TEXT}</i> {button.to_html()}'
