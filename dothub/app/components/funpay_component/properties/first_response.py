from __future__ import annotations

from pyconfigtree import Properties, IntParameter, StringParameter
from hubplatform.i18n import I18nString
from pyconfigtree.source.toml import TOMLSource
from hubplatform.app.properties_meta import PropertiesNodeMetaKeys

from dothub.app.properties import DynamicNode

from .offer_overrides import OfferOverrides


class FirstResponseToOfferNode(DynamicNode, Properties):
    mark_key = '__offer'

    def __init__(self, offer_id: str | int) -> None:
        super().__init__(
            node_id=str(offer_id),
            name=str(offer_id),
            description=I18nString('Настройки ответа на первое сообщение для определенного лота.'),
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


class FirstResponseOfferOverrides(OfferOverrides[FirstResponseToOfferNode]):
    dynamic_types = (FirstResponseToOfferNode,)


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

    async def add_for_offer(
        self,
        offer_id: str | int,
        save: bool = True,
    ) -> FirstResponseToOfferNode:
        return await self.offer_overrides.add_offer(offer_id, save=save)

    def has_offer(self, offer_id: int | str) -> bool:
        return self.offer_overrides.has_offer(offer_id)

    def get_offer(self, offer_id: int | str) -> FirstResponseToOfferNode | None:
        return self.offer_overrides.get_offer(offer_id)

    @property
    def has_offer_specific(self) -> bool:
        return bool(self.offer_overrides.persistent_subnodes)
