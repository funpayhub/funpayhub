from __future__ import annotations


__all__ = ['DynamicNode', 'DynamicNodesMixin']


from typing import Any, ClassVar

from pyconfigtree import Node


class DynamicNode(Node):
    """Base class for nodes that are created at runtime, not defined in code.

    For example, a custom command or the settings of a single offer.

    Combine it with the class of the node and put it first::

        class CommandNode(DynamicNode, Properties): ...

        class OfferText(DynamicNode, StringParameter): ...

    The full node ID consists of :attr:`mark_key`, two underscores and the ID passed by the
    caller: with the mark ``'offer'`` and the ID ``'123'``, the full ID is ``'offer__123'``.
    The mark shows which class a node belongs to and keeps its ID from clashing with the IDs of
    regular nodes.

    :param node_id: Node ID without the mark. Must be unique among the nodes with the same mark.
    :param kwargs: Arguments of the next base class, except ``node_id``.
    """

    mark_key: ClassVar[str]
    """Prefix of the full node ID, without the two underscores that follow it.

    Every subclass must define it as a non-empty string or inherit it. Otherwise, an error is
    raised when the subclass is defined.
    """

    def __init_subclass__(cls, **kwargs: Any) -> None:
        mark_key = getattr(cls, 'mark_key', None)

        if mark_key is None:
            raise TypeError(f'{cls.__name__!r} must define a `mark_key` ClassVar.')

        if not isinstance(cls.mark_key, str):
            raise TypeError(
                f'`mark_key` must be a non-empty string. Got: {type(cls.mark_key).__name__!r}',
            )
        if not cls.mark_key:
            raise ValueError('`mark_key` cannot be empty.')

        super().__init_subclass__(**kwargs)

    def __init__(self, node_id: str, **kwargs: Any) -> None:
        super().__init__(node_id=self.generate_id(node_id), **kwargs)
        self.key = node_id

    @property
    def clean_id(self) -> str:
        """Node ID without the mark."""
        return self.clear_id(self._id)

    @classmethod
    def generate_id(cls, node_id: str) -> str:
        """Return the full node ID: ``node_id`` with the mark of this class added.

        :param node_id: Node ID without the mark.
        """
        return f'{cls.mark_key}__{node_id}'

    @classmethod
    def is_this_property(cls, node_id: str) -> bool:
        """Check whether ``node_id`` starts with the mark of this class.

        :param node_id: Full node ID.
        """
        return node_id.startswith(f'{cls.mark_key}__')

    @classmethod
    def clear_id(cls, node_id: str) -> str:
        """Return ``node_id`` without the mark of this class.

        If ``node_id`` does not start with the mark, it is returned unchanged.

        :param node_id: Full node ID.
        """
        return node_id.removeprefix(f'{cls.mark_key}__')


class DynamicNodesMixin(Node):
    """Adds loading of :class:`DynamicNode` subnodes to a node.

    Put it before the class of the node::

        class CommandsProperties(DynamicNodesMixin, Properties): ...

    Regular nodes only load the subnodes they already have and skip unknown IDs.
    This class first creates the missing dynamic subnodes, then loads all of them as usual.
    """

    dynamic_types: ClassVar[tuple[type[DynamicNode], ...]] = ()
    """Types of dynamic subnodes that can be created while loading.

    Each type is created with a single positional argument: the node ID without the mark.
    All other arguments must be optional.

    The first type whose mark matches the node ID is used, so the order only matters for marks
    like ``'offer'`` and ``'offer__vip'``: IDs of the second type match both marks. In this case,
    put the longer mark first.
    """

    async def add_dynamic_node[T: DynamicNode](
        self,
        node_type: type[T],
        key: str,
        save: bool = True,
    ) -> T:
        """Create a dynamic subnode and attach it to this node.

        :param node_type: Type of the subnode. It must be in :attr:`dynamic_types`, otherwise the
            subnode will not be created again while loading.
        :param key: Node ID without the mark.
        :param save: Whether to save this node to the source.
        :raises NodeDuplicateError: If there is already a subnode with the same type and key.
        """
        node = await self.attach_node_with_hooks(node_type(key))
        if save:
            await self.save()
        return node

    def get_dynamic_node[T: DynamicNode](self, node_type: type[T], key: str) -> T | None:
        """Return a dynamic subnode or ``None`` if it does not exist.

        :param node_type: Type of the subnode.
        :param key: Node ID without the mark. It is always compared exactly.
        """
        node = self.get_node([node_type.generate_id(key)], _raise=False)
        return node if isinstance(node, node_type) else None

    async def load_from_dict(self, data_dict, validate=True, run_hook=False) -> None:
        """Create the missing dynamic subnodes and load all values from ``data_dict``.

        Existing subnodes are not created again, only their values are updated. Subnodes that
        are missing from ``data_dict`` are not removed. IDs that match neither a subnode nor
        a mark are skipped.

        Subnodes are attached without running the ``on_node_attached`` hook, even if ``run_hook``
        is ``True``.

        :param data_dict: Saved values by full node ID.
        :param validate: Whether to validate the loaded values.
        :param run_hook: Whether to run the hooks of the parameters whose values are loaded.
        """
        for node_id in data_dict:
            if node_id in self.persistent_subnodes:
                continue
            for cls in self.dynamic_types:
                if cls.is_this_property(node_id):
                    self.attach_node(cls(cls.clear_id(node_id)))
                    break
        await super().load_from_dict(data_dict, validate=validate, run_hook=run_hook)
