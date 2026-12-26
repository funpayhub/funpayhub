from __future__ import annotations


__all__ = [
    'TelegramHintsProperties',
]

from pyconfigtree import Properties, BoolParameter

from conclave.platform.i18n import I18nString


class TelegramHintsProperties(Properties):
    def __init__(self) -> None:
        super().__init__(
            node_id='funpay_component_notification_hints',
            name=I18nString('Подсказки FunPay компонента'),
            description=I18nString('Настройки подсказок в Telegram уведомлениях FunPay.'),
            metadata={'emoji': '💡'},
        )

        self.new_message = self.attach_node(
            BoolParameter(
                node_id='new_message',
                name=I18nString('В увед. о новом сообщении'),
                description=I18nString(
                    'Показывать ли подсказки в уведомлении о новом сообщении.',
                ),
                default_value=True,
            ),
        )

        self.new_sale = self.attach_node(
            BoolParameter(
                node_id='new_sale',
                name=I18nString('В увед. о новом заказе'),
                description=I18nString('Показывать ли подсказки в уведомлении о новом заказе.'),
                default_value=True,
            ),
        )

        self.new_review = self.attach_node(
            BoolParameter(
                node_id='new_review',
                name=I18nString('В увед. о новом отзыве'),
                description=I18nString('Показывать ли подсказки в уведомлении о новом отзыве.'),
                default_value=True,
            ),
        )
