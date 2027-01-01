from __future__ import annotations


__all__ = [
    'TelegramHintsProperties',
]

from pyconfigtree import Properties, BoolParameter

from conclave.platform.i18n import i


class TelegramHintsProperties(Properties):
    def __init__(self) -> None:
        super().__init__(
            node_id='funpay_component_notification_hints',
            name=i('Подсказки FunPay компонента'),
            description=i('Настройки подсказок в Telegram уведомлениях FunPay.'),
            metadata={'emoji': '💡'},
        )

        self.new_message = self.attach_node(
            BoolParameter(
                node_id='new_message',
                name=i('В увед. о новом сообщении'),
                description=i('Показывать ли подсказки в уведомлении о новом сообщении.'),
                default_value=True,
            ),
        )

        self.new_sale = self.attach_node(
            BoolParameter(
                node_id='new_sale',
                name=i('В увед. о новом заказе'),
                description=i('Показывать ли подсказки в уведомлении о новом заказе.'),
                default_value=True,
            ),
        )

        self.new_review = self.attach_node(
            BoolParameter(
                node_id='new_review',
                name=i('В увед. о новом отзыве'),
                description=i('Показывать ли подсказки в уведомлении о новом отзыве.'),
                default_value=True,
            ),
        )
