from __future__ import annotations


__all__ = ['AutoDeliveryNode', 'AutoDeliveryProperties']


from typing import TYPE_CHECKING

from pyconfigtree import Properties, BoolParameter, StringParameter
from hubplatform.i18n import I18nString
from pyconfigtree.source.toml import TOMLSource
from hubplatform.app.properties_meta import PropertiesNodeMetaKeys

from dothub.app.properties import DynamicNode, DynamicNodesMixin


class AutoDeliveryNode(DynamicNode, Properties):
    if TYPE_CHECKING:
        parent: AutoDeliveryProperties | None

    mark_key = '__auto_delivery_node__'

    def __init__(self, offer_name: str) -> None:
        super().__init__(
            node_id=offer_name,
            name=offer_name,
            description=f'Auto delivery options for {offer_name}',
            metadata={
                PropertiesNodeMetaKeys.frontend_allow_deletion: True,
                PropertiesNodeMetaKeys.frontend_show_subnode_values: [
                    ['delivery_text'],
                    ['goods_source'],
                ],
            },
        )

        self.auto_delivery = self.attach_node(
            BoolParameter(
                node_id='auto_delivery',
                name=I18nString('Автовыдача'),
                description=I18nString('nodesc'),
                default_value=True,
            ),
        )

        self.multi_delivery = self.attach_node(
            BoolParameter(
                node_id='multi_delivery',
                name=I18nString('Определять к-во товара'),
                description=I18nString('nodesc'),
                default_value=True,
            ),
        )

        self.goods_source = self.attach_node(
            StringParameter(
                node_id='goods_source',
                name=I18nString('Источник товаров'),
                description=I18nString('nodesc'),
                default_value='',
                metadata={'emoji': '🗳'},
            ),
        )

        self.delivery_text = self.attach_node(
            StringParameter(
                node_id='delivery_text',
                name=I18nString('Текст выдачи'),
                description=I18nString('nodesc'),
                default_value='',
            ),
        )


class AutoDeliveryProperties(DynamicNodesMixin, Properties):
    dynamic_types = (AutoDeliveryNode,)

    def __init__(self) -> None:
        super().__init__(
            node_id='auto_delivery',
            name=I18nString('Настройки автовыдачи'),
            description=I18nString('nodesc'),
            source=TOMLSource('config/auto_delivery.toml'),
            metadata={'emoji': '📦'},
        )

    async def add_auto_delivery_rule(self, offer_name: str) -> AutoDeliveryNode:
        return await self.attach_node_with_hooks(AutoDeliveryNode(offer_name))

    def get_auto_delivery_rule_node(self, offer_name: str) -> AutoDeliveryNode | None:
        key = AutoDeliveryNode.generate_id(offer_name)
        node = self.get_node([key], _raise=False)

        if not isinstance(node, AutoDeliveryNode):
            return None
        return node
