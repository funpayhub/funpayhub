from __future__ import annotations


__all__ = ['TelegramProperties']


from pyconfigtree import Properties, IntParameter, BoolParameter, ListParameter, StringParameter
from pyconfigtree.source.toml import TOMLSource

from conclave.platform.i18n import i

from .validators import proxy_validator, entries_validator
from .telegram_notifications import TelegramNotificationsProperties


class TelegramProperties(Properties):
    def __init__(self) -> None:
        super().__init__(
            node_id='telegram',
            name=i('app-telegram_component-properties-name', 'Telegram компонент'),
            description=i(
                'app-telegram_component-properties-description',
                'В данном разделе находятся настройки Telegram компонента Conclave.',
            ),
            metadata={'emoji': '🔷'},
            source=TOMLSource('config/telegram.toml'),
        )

        self.bot = self.attach_node(TelegramBot())
        self.appearance = self.attach_node(TelegramAppearance())
        self.notifications = self.attach_node(TelegramNotificationsProperties())


class TelegramBot(Properties):
    def __init__(self) -> None:
        super().__init__(
            node_id='bot',
            name=i('app-telegram_component-properties-bot-name', 'Telegram бот'),
            description=i(
                'app-telegram_component-properties-bot-description',
                'В данном разделе находятся настройки Telegram бота.',
            ),
            metadata={'emoji': '🤖'},
        )

        self.token = self.attach_node(
            StringParameter(
                node_id='token',
                name=i('app-telegram_component-properties-bot-token-name', 'Токен'),
                description=i(
                    'app-telegram_component-properties-bot-token-description',
                    'Токен Telegram бота. Можно получить у https://t.me/botfather.',
                ),
                default_value='',
                metadata={'emoji': '🔑', 'protect_value': True},
            ),
        )

        self.password = self.attach_node(
            StringParameter(
                node_id='password',
                name=i('app-telegram_component-properties-bot-password-name', 'Пароль'),
                description=i(
                    'app-telegram_component-properties-bot-password-description',
                    'Пароль для доступа к телеграм боту. '
                    'Требуется ввести только 1 раз при первом обращении к боту.',
                ),
                default_value='',
                metadata={'emoji': '🔑', 'protect_value': True},
            ),
        )

        self.authorized_users = self.attach_node(
            ListParameter(
                node_id='authorized_users',
                name=i(
                    'app-telegram_component-properties-authorized_users-name',
                    'Авторизированые пользователи',
                ),
                description=i(
                    'app-telegram_component-properties-authorized_users-description',
                    'ID пользователей, у которых есть доступ к телеграм боту.',
                ),
                default_factory=list,
                metadata={'emoji': '🔐'},
            ),
        )

        self.proxy = self.attach_node(
            StringParameter(
                node_id='proxy',
                name=i('app-telegram_component-properties-bot-proxy-name', 'Прокси'),
                description=i(
                    'app-telegram_component-properties-bot-proxy-description',
                    'Прокси для Telegram бота.',
                ),
                validator=proxy_validator,
                default_value='',
                metadata={'emoji': '🔗', 'protect_value': True},
            ),
        )


class TelegramAppearance(Properties):
    def __init__(self) -> None:
        super().__init__(
            node_id='appearance',
            name=i('app-telegram_component-properties-appearance-name', 'Внешний вид'),
            description=i(
                'app-telegram_component-properties-appearance-description',
                'Настройки внешнего вида Telegram бота.',
            ),
            metadata={'emoji': '🎨'},
        )

        self.max_menu_blocks = self.attach_node(
            IntParameter(
                node_id='max_menu_blocks',
                name=i(
                    'app-telegram_component-properties-appearance-max_menu_blocks-name',
                    'Кол-во элементов на странице',
                ),
                description=i(
                    'app-telegram_component-properties-appearance-max_menu_blocks-description',
                    'Максимальное кол-во элементов на 1 странице Telegam меню.\n'
                    'Является рекомендательным, а не обязательным правилом для '
                    'построителей меню.',
                ),
                default_value=6,
                validator=entries_validator,
                metadata={'emoji': '📋'},
            ),
        )

        self.new_message_appearance = self.attach_node(NewMessageNotificationAppearance())


class NewMessageNotificationAppearance(Properties):
    def __init__(self) -> None:
        super().__init__(
            node_id='new_message_appearance',
            name=i(
                'app-telegram_component-properties-appearance-new_message_notification-name',
                'Вид увед. о новых сообщениях',
            ),
            description=i(
                'app-telegram_component-properties-appearance-new_message_notification-description',
                'Настройки вида Telegram уведомлений о новых сообщениях в чатах FunPay.',
            ),
            metadata={'emoji': '💬'},
        )

        self.show_mine = self.attach_node(
            BoolParameter(
                node_id='show_mine',
                name=i(
                    'app-telegram_component-properties-appearance-new_message_notification-show_mine-name',
                    'Отображать мои сообщения',
                ),
                description=i(
                    'app-telegram_component-properties-appearance-new_message_notification-show_mine-description',
                    'Отображать ли сообщения, отправленные вами через FunPay (не через Conclave!)',
                ),
                default_value=False,
            ),
        )

        self.show_if_mine_only = self.attach_node(
            BoolParameter(
                node_id='show_if_mine_only',
                name=i(
                    'app-telegram_component-properties-appearance-new_message_notification-show_if_mine_only-name',
                    'Увед., если только мои',
                ),
                description=i(
                    'app-telegram_component-properties-appearance-new_message_notification-show_if_mine_only-description',
                    'Присылать ли уведомление о новых сообщениях в чате, '
                    'если все новые сообщения отправлены вами через FunPay (не через Conclave!)',
                ),
                default_value=False,
            ),
        )

        self.show_automatic = self.attach_node(
            BoolParameter(
                node_id='show_automatic',
                name=i(
                    'app-telegram_component-properties-appearance-new_message_notification-show_automatic-name',
                    'Отображать автоматические',
                ),
                description=i(
                    'app-telegram_component-properties-appearance-new_message_notification-show_automatic-description',
                    'Отображать ли сообщения, отправленные Conclave в автоматическом '
                    'режиме (автовыдача / автоответ / хуки / плагины и т.д.)',
                ),
                default_value=True,
            ),
        )

        self.show_automatic_only = self.attach_node(
            BoolParameter(
                node_id='show_automatic_only',
                name=i(
                    'app-telegram_component-properties-appearance-new_message_notification-show_automatic_only-name',
                    'Увед., если только автоматические',
                ),
                description=i(
                    'app-telegram_component-properties-appearance-new_message_notification-show_automatic_only-description',
                    'Присылать ли уведомление о новых сообщениях в чате, если все новые сообщения '
                    'отправлены Conclave в автоматическом режиме '
                    '(автовыдача / автоответ / хуки / плагины и т.д.)',
                ),
                default_value=True,
            ),
        )

        self.show_mine_from_app = self.attach_node(
            BoolParameter(
                node_id='show_mine_from_app',
                name=i(
                    'app-telegram_component-properties-appearance-new_message_notification-show_mine_from_app-name',
                    'Отображать мои через Conclave',
                ),
                description=i(
                    'app-telegram_component-properties-appearance-new_message_notification-show_mine_from_app-description',
                    'Отображать ли сообщения, которые были отправлены вами с помощью Conclave (через Telegram меню ответа на сообщения и т.д.)',
                ),
                default_value=False,
            ),
        )

        self.show_mine_from_app_only = self.attach_node(
            BoolParameter(
                node_id='show_mine_from_app_only',
                name=i(
                    'app-telegram_component-properties-appearance-new_message_notification-show_mine_from_app_only-name',
                    'Увед., если только мои через Conclave',
                ),
                description=i(
                    'app-telegram_component-properties-appearance-new_message_notification-show_mine_from_app_only-description',
                    'Присылать ли уведомление о новых сообщениях в чате, '
                    'если все новые сообщения отправлены вами через Conclave '
                    '(через Telegram меню ответа на сообщения и т.д.)',
                ),
                default_value=False,
            ),
        )
