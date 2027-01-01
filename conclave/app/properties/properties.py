from __future__ import annotations

from pyconfigtree import Properties, ListParameter
from pyconfigtree.source.toml import TOMLSource

from conclave.platform.i18n import i


class FunPayHubProperties(Properties):
    def __init__(self) -> None:
        super().__init__(
            node_id='props',
            name=i('app-properties-name', '️Настройки'),
            description=i('app-properties-description', 'Корневой раздел настроек FunPay Hub.'),
            source=TOMLSource('config/main.toml'),
        )

        self.message_templates = self.attach_node(
            ListParameter[str](
                node_id='message_templates',
                name=i('app-properties-message_templates-name', 'Быстрые сообщения'),
                description=i(
                    'app-properties-message_templates-description',
                    'Список заранее подготовленных текстов для быстрого ответа.\n'
                    'Вы можете сохранить часто используемые сообщения и затем выбирать их '
                    'из списка при ответе на входящие сообщения, не вводя текст вручную.',
                ),
                default_factory=list,
                metadata={'emoji': '📑'},
            ),
        )
