from __future__ import annotations


__all__ = [
    'FunPayNotificationsCategory',
]

from conclave.platform.i18n import i

from conclave.app.components.telegram_component.properties.telegram_notifications import (
    NotificationsChannel,
    NotificationsCategory,
)


class FunPayNotificationsCategory(NotificationsCategory):
    def __init__(self) -> None:
        super().__init__(
            node_id='funpay',
            name=i('FunPay'),
            description=i(''),
        )

        self.offer_raised = self.attach_node(
            NotificationsChannel(
                channel_id='offer_raised',
                name=i('Поднятие лотов'),
                description=i(''),
            ),
        )

        self.new_message = self.attach_node(
            NotificationsChannel(
                channel_id='new_message',
                name=i('Новое сообщение'),
                description=i(
                    'Список чатов, подписанных на уведомления о новых сообщениях '
                    '(формат: "chat_id.thread_it").',
                ),
            ),
        )

        self.new_sale = self.attach_node(
            NotificationsChannel(
                channel_id='new_sale',
                name=i('Новый заказ'),
                description=i(
                    'Список чатов, подписанных на уведомления о новых заказах '
                    '(формат: "chat_id.thread_it").',
                ),
            ),
        )

        self.sale_status_changed = self.attach_node(
            NotificationsChannel(
                channel_id='sale_status_changed',
                name=i('Изменение статуса заказа'),
                description=i(
                    'Список чатов, подписанных на уведомления об изменениях статус заказа '
                    '(завершение, возврат средств, переоткрытие и т.д.) '
                    '(формат: "chat_id.thread_it").',
                ),
            ),
        )

        self.review_1 = self.attach_node(
            NotificationsChannel(
                channel_id='review_1',
                name=i('Отзывы с 1 звездой'),
                description=i('nodesc'),
            ),
        )

        self.review_2 = self.attach_node(
            NotificationsChannel(
                channel_id='review_2',
                name=i('Отзывы с 2 звездами'),
                description=i('nodesc'),
            ),
        )

        self.review_3 = self.attach_node(
            NotificationsChannel(
                channel_id='review_3',
                name=i('Отзывы с 3 звездами'),
                description=i('nodesc'),
            ),
        )

        self.review_4 = self.attach_node(
            NotificationsChannel(
                channel_id='review_4',
                name=i('Отзывы с 4 звездами'),
                description=i('nodesc'),
            ),
        )

        self.review_5 = self.attach_node(
            NotificationsChannel(
                channel_id='review_5',
                name=i('Отзывы с 5 звездами'),
                description=i('nodesc'),
            ),
        )
