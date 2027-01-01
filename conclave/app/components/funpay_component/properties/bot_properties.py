from __future__ import annotations


__all__ = ['FunPayBotProperties']

from pyconfigtree import Properties, FloatParameter, StringParameter

from conclave.platform.i18n import i


# from .validators import proxy_validator


class FunPayBotProperties(Properties):
    def __init__(self) -> None:
        super().__init__(
            node_id='bot',
            name=i('Аккаунт'),
            description=i('nodesc'),
            metadata={'emoji': '🔧'},
        )

        self.proxy = self.attach_node(
            StringParameter(
                node_id='proxy',
                name=i('Прокси'),
                description=i(
                    'Позволяет скрыть ваш IP-адрес при работе с FunPay.\n'
                    'Используется только для запросов к FunPay, на остальной трафик не влияет.\n'
                    'Поддерживаются прокси HTTP(S) и SOCKS5.',
                ),
                default_value='',
                metadata={'emoji': '🌐', 'protect_value': True},
                # validator=proxy_validator,
            ),
        )

        self.user_agent = self.attach_node(
            StringParameter(
                node_id='user_agent',
                name=i('User Agent'),
                description=i(
                    'Строка, которая сообщает FunPay, какой браузер и устройство используются.\n'
                    'Помогает избежать лишних проверок и блокировок.\n'
                    'Используйте User Agent бразуера, из которого вы взяли golden key.',
                ),
                metadata={'emoji': '🌐', 'protect_value': True},
                default_value='',
            ),
        )

        self.golden_key = self.attach_node(
            StringParameter(
                node_id='golden_key',
                name=i('Golden Key (токен)'),
                description=i(
                    'Ключ доступа к вашему аккаунту FunPay.\n'
                    'Нужен для работы бота и выполнения запросов от вашего имени.',
                ),
                default_value='',
                metadata={'emoji': '🔑', 'protect_value': True},
            ),
        )

        self.runner_request_interval = self.attach_node(
            FloatParameter(
                node_id='runner_request_interval',
                name=i('Интервал получения событий'),
                description=i(
                    'Интервал между запросами к FunPay на получение событий.\n'
                    'Чем меньше интервал, тем быстрее FunPay Hub получает информацию о новых '
                    'сообщениях / заказах и т.д.\n\n',
                ),
                default_value=5.0,
                metadata={'emoji': '⏳'},
            ),
        )
