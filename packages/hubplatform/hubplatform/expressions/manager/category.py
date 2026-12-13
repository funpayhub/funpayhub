from __future__ import annotations


__all__ = [
    'CategoryPath',
    'ExpressionsCategoryInfo',
    'PLACEHOLDER_INFO',
    'ExpressionsCategoryNode',
]

from collections.abc import Mapping
from types import MappingProxyType
from typing import Generator
from dataclasses import dataclass


type CategoryPath = tuple[str, ...] | list[str]


@dataclass(frozen=True)
class ExpressionsCategoryInfo:
    """Expressions category human-readable info."""

    name: str
    """Expressions category name."""

    description: str
    """Expressions category description."""


PLACEHOLDER_INFO = ExpressionsCategoryInfo(
    name='Неизвестная категория',
    description='Эта категория была упомянута при добавлении выражений, '
                'однако никто так и не сказал, что это за категория :(',)


class ExpressionsCategoryNode:
    """A single node in the expression categories tree.

    Each node has an ID, which is unique among its siblings. A node's **path** is the
    IDs of the nodes leading to it from the root, in order, excluding the root itself:
    for ``root > general > math``, the path of ``math`` is ``('general', 'math')``,
    and the path of the root is ``()``.

    :param category_id: ID of this node.
    :param info: Category info. If omitted, placeholder info is used and the node is
        **undefined**. Undefined nodes are created implicitly for intermediate path
        segments and can be defined later with :meth:`define_subcategory`.
    :param can_be_attached: Whether this node can be attached to another node as a child.
        Defaults to `True`.
    """
    def __init__(
        self,
        category_id: str,
        info: ExpressionsCategoryInfo | None = None,
        can_be_attached: bool = True,
    ) -> None:
        if not isinstance(category_id, str):
            raise TypeError('Category ID must be a string.')
        if info is not None and not isinstance(info, ExpressionsCategoryInfo):
            raise TypeError(
                f'Category info must be an instance if `ExpressionsCategoryInfo`, not {type(info)}.'
            )

        self._id = category_id
        self._info = info if info is not None else PLACEHOLDER_INFO
        self._defined = info is not None
        self._parent: ExpressionsCategoryNode | None = None
        self._children: dict[str, ExpressionsCategoryNode] = {}
        self._can_be_attached = can_be_attached

    @property
    def id(self) -> str:
        """ID of this node."""
        return self._id

    @property
    def path(self) -> tuple[str, ...]:
        """Node's path: IDs of the nodes leading to it from the root, in order,
        excluding the root itself.
        """
        return tuple(reversed([i.id for i in self.chain_to_root]))[1:]

    @property
    def info(self) -> ExpressionsCategoryInfo:
        """Category human-readable info."""
        return self._info

    @property
    def defined(self) -> bool:
        """Whether the node has category info.

        A node is **undefined** if it was created without info, for example implicitly as an
        intermediate segment of a path. Its :attr:`info` is then a placeholder. A node becomes
        defined through :meth:`define_subcategory` or :meth:`merge_with`.
        """
        return self._defined

    @property
    def parent(self) -> ExpressionsCategoryNode | None:
        """Parent node."""
        return self._parent

    @property
    def children(self) -> Mapping[str, ExpressionsCategoryNode]:
        """Child nodes as a mapping, where each key is a child's ID and
        each value is a child node."""
        return MappingProxyType(self._children)

    @property
    def can_be_attached(self) -> bool:
        """Whether this node can be attached to another node as a child."""
        return self._can_be_attached

    @property
    def chain_to_root(self) -> Generator[ExpressionsCategoryNode, None, None]:
        """Yields this node, then its parent, then the parent's parent, and so on up to
        and including the topmost ancestor.

        Same as :attr:`ancestors`, but also yields this node first.
        """
        curr: ExpressionsCategoryNode | None = self
        while curr is not None:
            yield curr
            curr = curr._parent

    @property
    def ancestors(self) -> Generator[ExpressionsCategoryNode, None, None]:
        """Yields the parent of this node, then the parent's parent, and so on up to
        and including the topmost ancestor.

        Same as :attr:`chain_to_root`, but doesn't yield current node.
        """
        curr = self
        while curr._parent is not None:
            yield curr._parent
            curr = curr._parent

    @property
    def subtree(self) -> Generator[ExpressionsCategoryNode, None, None]:
        """Yields this node and every node below it, depth first: a node comes before its
        children, and each child's whole subtree comes before the next child.

        Same as :attr:`descendants`, but also yields this node first.
        """
        yield self
        for subcategory in self._children.values():
            yield from subcategory.subtree

    @property
    def descendants(self) -> Generator[ExpressionsCategoryNode, None, None]:
        """
        Yields every node bellow current node: a node comes before its
        children, and each child's whole subtree comes before the next child.

        Same as :attr:`subtree`, but doesn't yield current node.
        """
        for subcategory in self._children.values():
            yield subcategory
            yield from subcategory.ancestors

    def attach_node[T: ExpressionsCategoryNode](self, node: T) -> T:
        """
        Attaches another category node to this one as a child.

        :raises ValueError: If passed node is not attachable (`node.can_be_attached is False`) or
            if attachment of passed node will create a loop.

        :raises RuntimeError: If passed node already has a parent or if current node already
            has a child with the same ID.
        :param node:
        :return:
        """
        if node.can_be_attached:
            raise ValueError(
                'The passed subcategory cannot be attached to another category'
                ' because it is defined as a root category.'
            )
        if node.parent is not None:
            raise RuntimeError('The passed subcategory already has a parent.')

        if node.id in self._children:
            raise RuntimeError(
                f'Category {self.path} already has a subcategory with ID {node.id!r}.'
            )

        if any(i is node for i in self.chain_to_root):
            raise ValueError(
                'A category cannot be attached to itself or to one of its subcategories.'
            )

        self._children[node.id] = node
        node._parent = self
        return node

    def create_node(
        self,
        path: CategoryPath,
        raise_if_exists: bool = False,
    ) -> ExpressionsCategoryNode:
        """Creates the node at ``path`` and returns it. The new node is **undefined**, so its
        info is a placeholder. Missing intermediate nodes are created the same way.

        If the node already exists, it is returned unchanged, whether defined or not.

        :param path: Path to the node, relative to this node. Must not be empty.
        :param raise_if_exists: If ``True``, raise :class:`RuntimeError` when the node already
            exists instead of returning it. Intermediate nodes never raise.
        :return: The node at ``path``.

        :raises ValueError: If ``path`` is empty or not valid at any other way.
        :raises TypeError: If ``path`` is not tuple or list, or contain something expect strings.
        :raises RuntimeError: If the node exists and ``raise_if_exists`` is ``True``.
        """
        _check_path(path)
        node = self
        for node_id in path[:-1]:
            if node_id not in node._children:
                node.attach_node(ExpressionsCategoryNode(category_id=node_id))
            node = node._children[node_id]

        node_id = path[-1]
        if node_id in node._children:
            if not raise_if_exists:
                return node._children[node_id]
            raise RuntimeError(f'Category {path!r} already exists.')
        return node.attach_node(ExpressionsCategoryNode(category_id=path[-1]))

    def define_subcategory(
        self,
        path: CategoryPath,
        info: ExpressionsCategoryInfo,
    ) -> ExpressionsCategoryNode:
        _check_path(path)
        node = self.create_node(path)
        if node.defined:
            raise RuntimeError(f'Node {path!r} already defined.')
        node._info = info
        node._defined = True
        return node

    def merge_with(
        self,
        *categories: ExpressionsCategoryNode,
        skip_existing: bool = True,
    ) -> None:
        for category in categories:
            if category is self:
                raise RuntimeError('A category cannot be merged into itself.')

        plan = [
            (path, node._info if node._defined else None)
            for category in categories
            for path, node in category._relative_nodes()
        ]

        infos: dict[tuple[str, ...], ExpressionsCategoryInfo] = {}
        for path, info in plan:
            if info is None:
                continue
            own = self._find(path)
            current = infos.get(path, own._info if own is not None and own._defined else None)
            if current is None:
                infos[path] = info
            elif current != info and not skip_existing:
                raise RuntimeError(
                    f'Category {self.path + path!r} is already defined differently.'
                )

        for path, _ in plan:
            node = self.create_node(path) if path else self
            if path in infos:
                node._info = infos[path]
                node._defined = True

    def _relative_nodes(
        self,
    ) -> Generator[tuple[tuple[str, ...], ExpressionsCategoryNode], None, None]:

        def walk(
            node: ExpressionsCategoryNode, path: tuple[str, ...]
        ) -> Generator[tuple[tuple[str, ...], ExpressionsCategoryNode], None, None]:
            yield path, node
            for subcategory_id, subcategory in node._children.items():
                yield from walk(subcategory, (*path, subcategory_id))

        yield from walk(self, ())

    def _find(self, path: tuple[str, ...]) -> ExpressionsCategoryNode | None:
        node = self
        for node_id in path:
            if node_id not in node._children:
                return None
            node = node._children[node_id]
        return node


def _check_path(path: CategoryPath) -> None:
    if not path:
        raise ValueError('Path cannot be empty.')

    if not isinstance(path, (tuple, list)):
        raise TypeError(f'Path must be a tuple/list of strings, not {type(path)}.')

    for index, node in enumerate(path):
        if not isinstance(node, str):
            raise TypeError(
                f'Path must be a tuple/list of strings, but node at {index} is not a string.'
            )
