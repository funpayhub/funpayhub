"""Base classes for settings that apply to specific offers.

The nodes of the offers are created at runtime, when the user adds an offer or when the saved
settings are loaded (see :class:`~conclave.app.properties.DynamicNode`).

An offer is identified in one of two ways:

* by its ID (:class:`OfferIdNode`): always points to exactly one offer;
* by its name (:class:`OfferNameNode`): can match several offers, because the saved name can be
  only a part of the real one.

There are two base classes for the node that stores the offers:

* :class:`OffersByName`: stores offers by name only. Use it when the offer ID is not known at the
  time of the lookup;
* :class:`OfferOverrides`: stores offers both by ID and by name. Use it when the settings of an
  offer replace the general settings of the parent node.

To add such settings, combine the base classes with your own node::

    class GreetingNode(Properties):
        def __init__(self, node_id: str, name: str) -> None:
            super().__init__(node_id=node_id, name=name)
            self.text = self.attach_node(StringParameter(node_id='text', default_value=''))

    class GreetingIdNode(OfferIdNode, GreetingNode): ...

    class GreetingNameNode(OfferNameNode, GreetingNode): ...

    class GreetingOverrides(OfferOverrides[GreetingIdNode, GreetingNameNode]):
        dynamic_types = (GreetingIdNode, GreetingNameNode)

        def __init__(self) -> None:
            super().__init__(node_id='offer_overrides', name='For specific offers')

Then add offers and look them up::

    await overrides.add_by_id(123)
    await overrides.add_by_name('Robux')

    overrides.get_by_id(123)  # GreetingIdNode
    overrides.get_by_name('Robux')  # GreetingNameNode
    overrides.get_by_name('1000 Robux')  # None
    overrides.get_by_name('1000 Robux', fullmatch=False)  # GreetingNameNode
"""

from __future__ import annotations


__all__ = [
    'OfferIdNode',
    'OffersByName',
    'OfferNameNode',
    'OfferOverrides',
]

from typing import Any, cast

from pyconfigtree import Properties

from conclave.app.properties import DynamicNode, DynamicNodesMixin


class OfferIdNode(DynamicNode):
    """Base class for the settings of an offer that is identified by its ID.

    :param offer_id: Offer ID. Not always a number: e.g. ``'123456-789-10-11-12'``.
    """

    mark_key = '__offer_id'

    def __init__(self, offer_id: str) -> None:
        super().__init__(offer_id, name=offer_id)


class OfferNameNode(DynamicNode):
    """Base class for the settings of offers that are identified by their name.

    :param offer_name: Offer name or a part of it.
    :param kwargs: Arguments of the next base class, except ``node_id`` and ``name``.
    """

    mark_key = '__offer_name'

    def __init__(self, offer_name: str, **kwargs: Any) -> None:
        super().__init__(offer_name, name=offer_name, **kwargs)


class OffersByName[NameNode_T: OfferNameNode](DynamicNodesMixin):
    """Adds the settings of offers that are identified by their name to a node.

    Put it before the class of the node::

        class OffersProperties(OffersByName[OfferNode], Properties): ...

    Subclasses must define ``dynamic_types`` with a subclass of :class:`OfferNameNode`.
    """

    @property
    def name_type(self) -> type[NameNode_T]:
        """Type of the node with the settings of offers identified by their name."""
        node_type = next(i for i in self.dynamic_types if issubclass(i, OfferNameNode))
        return node_type

    async def add_by_name(self, offer_name: str, save: bool = True) -> NameNode_T:
        """Create the settings of offers with the given name.

        :param offer_name: Offer name or a part of it.
        :param save: Whether to save the settings to the source.
        :raises NodeDuplicateError: If there are already settings for this name.
        """
        return await self.add_dynamic_node(self.name_type, offer_name, save=save)

    def get_by_name(self, offer_name: str, *, fullmatch: bool = True) -> NameNode_T | None:
        """Return the settings saved for an offer name or ``None`` if there are none.

        :param offer_name: Offer name.
        :param fullmatch: If ``True``, the saved name must be equal to ``offer_name``.
            If ``False``, it is enough for ``offer_name`` to contain the saved name. An exact
            match is still preferred, then the longest saved name.
        """
        node = self.get_dynamic_node(self.name_type, offer_name)
        if node is not None or fullmatch:
            return node

        matches = [
            i
            for i in self.persistent_subnodes.values()
            if isinstance(i, self.name_type) and i.clean_id in offer_name
        ]
        return max(matches, key=lambda i: len(i.clean_id), default=None)

    def has_name(self, offer_name: str, *, fullmatch: bool = True) -> bool:
        """Check whether there are settings for an offer name.

        :param offer_name: Offer name.
        :param fullmatch: Same as in :meth:`get_by_name`.
        """
        return self.get_by_name(offer_name, fullmatch=fullmatch) is not None


class OfferOverrides[IdNode_T: OfferIdNode, NameNode_T: OfferNameNode](
    OffersByName[NameNode_T],
    Properties,
):
    """Settings of specific offers that replace the general settings of the parent node.

    An offer is identified either by its ID or by its name. IDs and names are stored separately
    and never match each other.

    Subclasses must define ``dynamic_types`` with exactly two types: a subclass of
    :class:`OfferIdNode`, then a subclass of :class:`OfferNameNode`.
    """

    @property
    def id_type(self) -> type[IdNode_T]:
        """Type of the node with the settings of an offer identified by its ID."""
        return cast('type[IdNode_T]', self.dynamic_types[0])

    @property
    def has_offers(self) -> bool:
        """Whether at least one offer has its own settings."""
        return bool(self.persistent_subnodes)

    async def add_by_id(self, offer_id: int | str, save: bool = True) -> IdNode_T:
        """Create the settings of an offer with the given ID.

        :param offer_id: Offer ID.
        :param save: Whether to save the settings to the source.
        :raises NodeDuplicateError: If there are already settings for this ID.
        """
        return await self.add_dynamic_node(self.id_type, str(offer_id), save=save)

    def get_by_id(self, offer_id: int | str) -> IdNode_T | None:
        """Return the settings saved for an offer ID or ``None`` if there are none.

        :param offer_id: Offer ID. It is always compared exactly.
        """
        return self.get_dynamic_node(self.id_type, str(offer_id))

    def has_id(self, offer_id: int | str) -> bool:
        """Check whether there are settings for an offer ID.

        :param offer_id: Offer ID.
        """
        return self.get_by_id(offer_id) is not None
