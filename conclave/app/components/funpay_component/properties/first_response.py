from __future__ import annotations

from pyconfigtree import Properties, IntParameter, StringParameter
from pyconfigtree.source.toml import TOMLSource

from conclave.platform.i18n import I18nString
from conclave.platform.app.properties_meta import PropertiesNodeMetaKeys

from .offer_overrides import OfferIdNode, OfferNameNode, OfferOverrides


class FirstResponseToOfferNode(Properties):
    def __init__(self, node_id: str, name: str) -> None:
        super().__init__(
            node_id=node_id,
            name=name,
            description=I18nString(
                'Настройки приветствия для этого лота. '
                'Заменяют общие настройки из раздела «Приветствие».',
            ),
            metadata={
                PropertiesNodeMetaKeys.frontend_allow_deletion: True,
                PropertiesNodeMetaKeys.frontend_show_subnode_values: [
                    ['text'],
                ],
            },
        )

        self.text = self.attach_node(
            StringParameter(
                node_id='text',
                name=I18nString('Текст приветствия'),
                description=I18nString(
                    'Текст, который будет отправлен пользователю при первом сообщении.',
                ),
                default_value='',
                metadata={'emoji': '✉️'},
            ),
        )


class FirstResponseToOfferIdNode(OfferIdNode, FirstResponseToOfferNode): ...


class FirstResponseToOfferNameNode(OfferNameNode, FirstResponseToOfferNode): ...


class FirstResponseOfferOverrides(
    OfferOverrides[FirstResponseToOfferIdNode, FirstResponseToOfferNameNode],
):
    dynamic_types = (FirstResponseToOfferIdNode, FirstResponseToOfferNameNode)

    def __init__(self) -> None:
        super().__init__(
            node_id='offer_overrides',
            name=I18nString('Для отдельных лотов'),
            description=I18nString(
                'Настройки приветствия для отдельных лотов. '
                'Заменяют общие настройки из раздела «Приветствие».',
            ),
            metadata={'emoji': '🎯'},
        )


class FirstResponseProperties(Properties):
    def __init__(self) -> None:
        super().__init__(
            node_id='first_response',
            name=I18nString('Приветствие'),
            description=I18nString('Настройка ответа на первое сообщение.'),
            source=TOMLSource('config/funpay/first_response.toml'),
            metadata={
                'emoji': '✉️',
                PropertiesNodeMetaKeys.frontend_show_subnode_values: [
                    ['text'],
                ],
            },
        )

        self.text = self.attach_node(
            StringParameter(
                node_id='text',
                name=I18nString('Текст приветствия'),
                description=I18nString(
                    'Текст, который будет отправлен пользователю при первом сообщении.',
                ),
                default_value='',
                metadata={'emoji': '✉️'},
            ),
        )

        self.timeout = self.attach_node(
            IntParameter(
                node_id='timeout',
                name=I18nString('Время сброса'),
                description=I18nString(
                    'Время в секундах, после которого сообщение от пользователя снова будет '
                    'считаться новым.',
                ),
                default_value=86400,
            ),
        )

        self.offer_overrides = self.attach_node(FirstResponseOfferOverrides())
