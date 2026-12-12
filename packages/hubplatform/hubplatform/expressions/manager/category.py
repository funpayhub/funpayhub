from __future__ import annotations


__all__ = [
    'CategoryPath',
    'ExpressionsCategoryInfo',
    'default_info',
    'ExpressionsCategoryNode',
]


from typing import Generator
from dataclasses import dataclass


type CategoryPath = tuple[str, ...] | list[str]


@dataclass(frozen=True)
class ExpressionsCategoryInfo:
    name: str
    description: str


def default_info() -> ExpressionsCategoryInfo:
    return ExpressionsCategoryInfo(
        name='Без названия',
        description='Без описания',
    )


class ExpressionsCategoryNode:
    def __init__(
        self,
        category_id: str,
        info: ExpressionsCategoryInfo | None = None,
        root: bool = False,
    ) -> None:
        if not isinstance(category_id, str):
            raise TypeError('Category ID must be a string.')
        if info is not None and not isinstance(info, ExpressionsCategoryInfo):
            raise TypeError(
                f'Category info must be an instance if `ExpressionsCategoryInfo`, not {type(info)}.'
            )

        self._id = category_id
        self._info = info if info is not None else default_info()
        self._defined = info is not None
        self._parent: ExpressionsCategoryNode | None = None
        self._subcategories: dict[str, ExpressionsCategoryNode] = {}
        self._root = root

    @property
    def id(self) -> str:
        return self._id

    @property
    def path(self) -> tuple[str, ...]:
        return tuple(reversed([i.id for i in self.chain_to_root]))[1:]

    @property
    def info(self) -> ExpressionsCategoryInfo:
        return self._info

    @property
    def defined(self) -> bool:
        return self._defined

    @property
    def parent(self) -> ExpressionsCategoryNode | None:
        return self._parent

    @property
    def subcategories(self) -> dict[str, ExpressionsCategoryNode]:
        return self._subcategories.copy()

    @property
    def is_root(self) -> bool:
        return self._root

    @property
    def chain_to_root(self) -> Generator[ExpressionsCategoryNode, None, None]:
        curr: ExpressionsCategoryNode | None = self
        while curr is not None:
            yield curr
            curr = curr._parent

    @property
    def chain_to_tails(self) -> Generator[ExpressionsCategoryNode, None, None]:
        yield self
        for subcategory in self._subcategories.values():
            yield from subcategory.chain_to_tails

    def attach_subcategory[T: ExpressionsCategoryNode](self, subcategory: T) -> T:
        if subcategory.is_root:
            raise ValueError(
                'The passed subcategory cannot be attached to another category'
                ' because it is defined as a root category.'
            )
        if subcategory.parent is not None:
            raise ValueError('The passed subcategory already has a parent.')

        if subcategory.id in self._subcategories:
            raise RuntimeError(
                f'Category {self.path} already has a subcategory with ID {subcategory.id!r}.'
            )

        if any(i is subcategory for i in self.chain_to_root):
            raise ValueError(
                'A category cannot be attached to itself or to one of its subcategories.'
            )

        self._subcategories[subcategory.id] = subcategory
        subcategory._parent = self
        return subcategory

    def create_subcategory(
        self,
        path: CategoryPath,
        info: ExpressionsCategoryInfo | None = None,
        raise_if_exists: bool = False,
    ) -> ExpressionsCategoryNode:
        _check_path(path)
        node = self
        for node_id in path[:-1]:
            if node_id not in node._subcategories:
                node.attach_subcategory(ExpressionsCategoryNode(category_id=node_id))
            node = node._subcategories[node_id]

        node_id = path[-1]
        if node_id in node._subcategories:
            if not raise_if_exists:
                return node._subcategories[node_id]
            raise RuntimeError(f'Category {path!r} already exists.')
        return node.attach_subcategory(ExpressionsCategoryNode(category_id=path[-1], info=info))

    def define_subcategory(
        self,
        path: CategoryPath,
        info: ExpressionsCategoryInfo,
    ) -> ExpressionsCategoryNode:
        _check_path(path)
        node = self.create_subcategory(path)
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
            node = self.create_subcategory(path) if path else self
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
            for subcategory_id, subcategory in node._subcategories.items():
                yield from walk(subcategory, (*path, subcategory_id))

        yield from walk(self, ())

    def _find(self, path: tuple[str, ...]) -> ExpressionsCategoryNode | None:
        node = self
        for node_id in path:
            if node_id not in node._subcategories:
                return None
            node = node._subcategories[node_id]
        return node


def _check_path(path: CategoryPath) -> None:
    if not path:
        raise ValueError('Path cannot be empty.')

    if not isinstance(path, (tuple, list)):
        raise ValueError(f'Path must be a tuple/list of strings, not {type(path)}.')

    for index, node in enumerate(path):
        if not isinstance(node, str):
            raise TypeError(
                f'Path must be a tuple/list of strings, but node at {index} is not a string.'
            )
