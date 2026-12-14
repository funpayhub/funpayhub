from __future__ import annotations

from collections.abc import Iterator

import pytest
from hubplatform.expressions.manager.category import (
    ExpressionsCategoryInfo,
    ExpressionsCategoryNode,
)


type _NodeWithAncestors = tuple[ExpressionsCategoryNode, tuple[ExpressionsCategoryNode, ...]]


# todo: Merging tests


def walk(
    node: ExpressionsCategoryNode,
    ancestors: tuple[ExpressionsCategoryNode, ...] = (),
) -> Iterator[_NodeWithAncestors]:
    """Yields every node of the tree with its ancestors, closest first."""
    yield node, ancestors
    for child in node.children.values():
        yield from walk(child, (node, *ancestors))


@pytest.fixture
def categories_tree() -> ExpressionsCategoryNode:
    def build_subtree(to: ExpressionsCategoryNode, depth: int = 4) -> None:
        if depth <= 0:
            return

        for name in 'abcd':
            node = ExpressionsCategoryNode(name)
            to.attach_node(node)
            build_subtree(node, depth - 1)

    root = ExpressionsCategoryNode('root')
    build_subtree(root)
    return root


class TestExpressionCategoryNodesAttachment:
    def test_node_attachment(self) -> None:
        root = ExpressionsCategoryNode('root')
        node = ExpressionsCategoryNode('node')

        root.attach_node(node)

        assert 'node' in root.children
        assert root.children['node'] is node
        assert node.parent is root

    def test_can_be_attached_property(self) -> None:
        root = ExpressionsCategoryNode('root', can_be_attached=False)
        node = ExpressionsCategoryNode('')

        with pytest.raises(ValueError):
            node.attach_node(root)

        assert root.attach_node(node) is node

    def test_attaching_to_itself_raises_error(self) -> None:
        node = ExpressionsCategoryNode('')

        with pytest.raises(RuntimeError, match='cannot be attached to itself'):
            node.attach_node(node)

    def test_loop_detection(self) -> None:
        node1 = ExpressionsCategoryNode('node1')
        node2 = ExpressionsCategoryNode('node2')
        node1.attach_node(node2)

        with pytest.raises(RuntimeError, match='cannot be attached to itself'):
            node2.attach_node(node1)

    def test_attaching_attached_node_raises_error(self) -> None:
        node1 = ExpressionsCategoryNode('node1')
        node2 = ExpressionsCategoryNode('node2')
        node1.attach_node(node2)

        with pytest.raises(RuntimeError, match='already has a parent'):
            node1.attach_node(node2)

    def test_attaching_duplicate_node_raises_error(self) -> None:
        node1 = ExpressionsCategoryNode('node1')
        node2 = ExpressionsCategoryNode('node2')
        fake_node2 = ExpressionsCategoryNode(node2.id)

        node1.attach_node(node2)

        with pytest.raises(RuntimeError, match='already has a subcategory with ID'):
            node1.attach_node(fake_node2)


class TestExpressionsCategoryNodeProperties:
    def test_path(self, categories_tree: ExpressionsCategoryNode) -> None:
        for node, ancestors in walk(categories_tree):
            assert node.path == tuple(i.id for i in reversed(ancestors[:-1])) + (
                (node.id,) if node.parent is not None else ()
            )

    def test_relative_path(self, categories_tree: ExpressionsCategoryNode) -> None:
        nodes = list(walk(categories_tree))

        for node, ancestors in nodes:
            for other_node, _ in nodes:
                # other_node in nodes ancestors
                is_relative = other_node is node or any(other_node is i for i in ancestors)

                if not is_relative:
                    with pytest.raises(RuntimeError, match='is not a descendant of'):
                        node.get_relative_path(other_node)
                    continue

                expected_path = []
                if node is not other_node:
                    expected_path.append(node.id)
                    for i in ancestors:
                        if i is other_node:
                            break
                        expected_path.append(i.id)
                    expected_path.reverse()

                assert node.get_relative_path(other_node) == tuple(expected_path), (
                    node.path,
                    other_node.path,
                )

    def test_is_descendant_of(self, categories_tree: ExpressionsCategoryNode) -> None:
        nodes = list(walk(categories_tree))

        for node, ancestors in nodes:
            for other, _ in nodes:
                other_is_ancestor = any(other is i for i in ancestors)  # other in ancestors
                assert node.is_descendant_of(other) == other_is_ancestor, (node.path, other.path)

    def test_is_descendant_of_other_tree(self, categories_tree: ExpressionsCategoryNode) -> None:
        other_root = ExpressionsCategoryNode('root')
        child = other_root.attach_node(ExpressionsCategoryNode('a'))

        for node, _ in walk(categories_tree):
            assert not node.is_descendant_of(other_root)
            assert not child.is_descendant_of(node)

    def test_is_descendant_of_wrong_type(self, categories_tree: ExpressionsCategoryNode) -> None:
        with pytest.raises(TypeError):
            categories_tree.is_descendant_of('root')  # type: ignore[arg-type]

    def test_is_ancestor_of(self, categories_tree: ExpressionsCategoryNode) -> None:
        nodes = list(walk(categories_tree))

        for node, _ in nodes:
            for other, other_ancestors in nodes:
                node_is_ancestor = any(
                    node is i for i in other_ancestors
                )  # node in other_ancestors
                assert node.is_ancestor_of(other) == node_is_ancestor, (node.path, other.path)

    def test_is_ancestor_of_other_tree(self, categories_tree: ExpressionsCategoryNode) -> None:
        other_root = ExpressionsCategoryNode('root')
        child = other_root.attach_node(ExpressionsCategoryNode('a'))

        for node, _ in walk(categories_tree):
            assert not node.is_ancestor_of(other_root)
            assert not child.is_ancestor_of(node)

    def test_is_ancestor_of_wrong_type(self, categories_tree: ExpressionsCategoryNode) -> None:
        with pytest.raises(TypeError):
            categories_tree.is_ancestor_of('root')  # type: ignore[arg-type]

    def test_ancestors(self, categories_tree: ExpressionsCategoryNode) -> None:
        for node, ancestors in walk(categories_tree):
            assert all(i is j for i, j in zip(node.ancestors, ancestors))

    def test_chain_to_root(self, categories_tree: ExpressionsCategoryNode) -> None:
        for node, ancestors in walk(categories_tree):
            assert all(i is j for i, j in zip(node.chain_to_root, (node, *ancestors)))

    def test_descendants(self, categories_tree: ExpressionsCategoryNode) -> None:
        for node, _ in walk(categories_tree):
            expected = [i for i, _ in walk(node)][1:]
            assert list(node.descendants) == expected, node.path

    def test_subtree(self, categories_tree: ExpressionsCategoryNode) -> None:
        for node, _ in walk(categories_tree):
            expected = [i for i, _ in walk(node)]
            assert list(node.subtree) == expected, node.path


class TestExpressionsCategoryNodeCreation:
    def test_node_creation(self) -> None:
        root = ExpressionsCategoryNode('root')
        new_node = root.create_node(('a',))

        assert 'a' in root.children
        assert root.children['a'] is new_node
        assert new_node.parent is root
        assert new_node.defined is False

    def test_node_creation_with_empty_path(self) -> None:
        root = ExpressionsCategoryNode('root')

        assert root.create_node(()) is root

    def test_intermediate_nodes_creation(self) -> None:
        root = ExpressionsCategoryNode('root')
        new_node = root.create_node(('a', 'b'))

        assert 'a' in root.children

        intermediate_node = root.children['a']
        assert intermediate_node.parent is root
        assert intermediate_node.defined is False

        assert 'b' in intermediate_node.children
        assert intermediate_node.children['b'] is new_node
        assert new_node.parent is intermediate_node
        assert new_node.defined is False

    def test_duplicate_node_creation_returns_existing_node(self) -> None:
        root = ExpressionsCategoryNode('root')
        new_node = root.create_node(('a',))
        duplicate_node = root.create_node(('a',))

        assert duplicate_node is new_node

    def test_duplicate_node_raises_error(self) -> None:
        root = ExpressionsCategoryNode('root')
        root.create_node(('a',))

        with pytest.raises(RuntimeError, match='already exists'):
            root.create_node(('a',), raise_if_exists=True)


class TestExpressionsCategoryNodeDefinition:
    def test_node_definition(self) -> None:
        root = ExpressionsCategoryNode('root')
        node = root.create_node(('a',))
        info = ExpressionsCategoryInfo(name='name', description='description')
        root.define_node(('a',), info)

        assert root.defined is False
        assert node.defined is True
        assert node.info is info

    def test_node_definition_with_empty_path(self) -> None:
        root = ExpressionsCategoryNode('root')
        node = root.create_node(('a',))
        info = ExpressionsCategoryInfo(name='name', description='description')
        root.define_node((), info)

        assert node.defined is False
        assert root.defined is True
        assert root.info is info

    def test_node_definition_creates_non_existing_nodes(self) -> None:
        root = ExpressionsCategoryNode('root')
        info = ExpressionsCategoryInfo(name='name', description='description')
        node = root.define_node(('a',), info)

        assert root.defined is False
        assert 'a' in root.children
        assert root.children['a'] is node
        assert node.defined is True
        assert node.info is info

    def test_node_definition_creates_intermediate_nodes(self) -> None:
        root = ExpressionsCategoryNode('root')
        info = ExpressionsCategoryInfo(name='name', description='description')
        node = root.define_node(('a', 'b'), info)

        assert root.defined is False
        assert 'a' in root.children

        intermediate_node = root.children['a']
        assert intermediate_node.defined is False
        assert intermediate_node.parent is root

        assert 'b' in intermediate_node.children
        assert intermediate_node.children['b'] is node
        assert node.defined is True
        assert node.info is info

    def test_definition_of_defined_node_raises_error(self) -> None:
        root = ExpressionsCategoryNode(
            'root', info=ExpressionsCategoryInfo(name='name', description='description')
        )

        with pytest.raises(RuntimeError, match='already defined'):
            root.define_node((), ExpressionsCategoryInfo(name='name', description='description'))
