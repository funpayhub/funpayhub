from __future__ import annotations


__all__ = [
    'OnSaleConfirmation',
    'SaleConfirmationNode',
    'SaleConfirmationToOfferIdNode',
    'SaleConfirmationToOfferNameNode',
    'SaleConfirmationToOfferNode',
]

from typing import Any

from pyconfigtree import Properties, BoolParameter, StringParameter

from conclave.platform.i18n import I18nString
from conclave.platform.app.properties_meta import PropertiesNodeMetaKeys

from .offer_overrides import OfferIdNode, OfferNameNode, OfferOverrides


class SaleConfirmationNode(Properties):
    def __init__(
        self,
        node_id: str,
        name: str,
        description: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            node_id=node_id,
            name=name,
            description=description,
            metadata={
                PropertiesNodeMetaKeys.frontend_show_subnode_values: [
                    ['response_text'],
                ],
                **(metadata or {}),
            },
        )

        self.reply_in_chat = self.attach_node(
            BoolParameter(
                node_id='reply_in_chat',
                name=I18nString('Отвечать в чате'),
                description=I18nString(
                    'Отправлять ли ответное сообщение в чат при подтверждении заказа.',
                ),
                default_value=True,
            ),
        )

        self.response_text = self.attach_node(
            StringParameter(
                node_id='response_text',
                name=I18nString('Текст ответного сообщения'),
                description=I18nString(
                    'Текст, который будет отправлен в чат при подтверждении заказа.',
                ),
                default_value='',
                metadata={'emoji': '📝'},
            ),
        )


class SaleConfirmationToOfferNode(SaleConfirmationNode):
    def __init__(self, node_id: str, name: str) -> None:
        super().__init__(
            node_id=node_id,
            name=name,
            description=I18nString(
                'Настройки подтверждения заказа для этого лота. '
                'Заменяют общие настройки из раздела «Подтверждение заказа».',
            ),
            metadata={PropertiesNodeMetaKeys.frontend_allow_deletion: True},
        )


class SaleConfirmationToOfferIdNode(OfferIdNode, SaleConfirmationToOfferNode): ...


class SaleConfirmationToOfferNameNode(OfferNameNode, SaleConfirmationToOfferNode): ...


class SaleConfirmationOfferOverrides(
    OfferOverrides[SaleConfirmationToOfferIdNode, SaleConfirmationToOfferNameNode],
):
    dynamic_types = (SaleConfirmationToOfferIdNode, SaleConfirmationToOfferNameNode)

    def __init__(self) -> None:
        super().__init__(
            node_id='offer_overrides',
            name=I18nString('Для отдельных лотов'),
            description=I18nString(
                'Настройки подтверждения заказа для отдельных лотов. '
                'Заменяют общие настройки из раздела «Подтверждение заказа».',
            ),
            metadata={'emoji': '🎯'},
        )


class OnSaleConfirmation(SaleConfirmationNode):
    def __init__(self) -> None:
        super().__init__(
            node_id='on_sale_confirmation',
            name=I18nString('Подтверждение заказа'),
            description='Настройки действий связанных с подтверждением заказа.',
            metadata={'emoji': '✅'},
        )

        self.offer_overrides = self.attach_node(SaleConfirmationOfferOverrides())
