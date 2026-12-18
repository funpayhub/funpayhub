from __future__ import annotations


__all__ = ['OfferOverrides']

from typing import cast

from pyconfigtree import Properties
from hubplatform.i18n import I18nString

from dothub.app.properties import DynamicNode, DynamicNodesMixin


class OfferOverrides[T: DynamicNode](DynamicNodesMixin, Properties):
    """Settings of specific offers that replace the general settings of the parent node.

    Subclasses must define ``dynamic_types`` with exactly one type: the node with
    the settings of a single offer. It is created with the offer ID as the only argument.
    """

    def __init__(self) -> None:
        super().__init__(
            node_id='offer_overrides',
            name=I18nString('Для отдельных лотов'),
            description=I18nString('Настройки, которые заменяют общие для выбранных лотов'),
            metadata={'emoji': '🎯'},
        )

    @property
    def override_type(self) -> type[T]:
        """Type of the node with the settings of a single offer."""
        return cast('type[T]', self.dynamic_types[0])

    @property
    def has_offers(self) -> bool:
        """Whether at least one offer has its own settings."""
        return bool(self.persistent_subnodes)

    async def add_offer(self, offer_id: int | str, save: bool = True) -> T:
        """Create the settings of an offer.

        :param offer_id: Offer ID.
        :param save: Whether to save the settings to the source.
        :raises NodeDuplicateError: If the offer already has its own settings.
        """
        node = await self.attach_node_with_hooks(self.override_type(str(offer_id)))
        if save:
            await self.save()
        return node

    def get_offer(self, offer_id: int | str) -> T | None:
        """Return the settings of an offer or ``None`` if it has no settings of its own.

        :param offer_id: Offer ID.
        """
        key = self.override_type.generate_id(str(offer_id))
        node = self.get_node([key], _raise=False)
        return node if isinstance(node, self.override_type) else None

    def has_offer(self, offer_id: int | str) -> bool:
        """Check whether an offer has its own settings.

        :param offer_id: Offer ID.
        """
        return self.get_offer(offer_id) is not None
