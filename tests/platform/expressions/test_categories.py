from __future__ import annotations

from dataclasses import replace
from collections.abc import Iterator, Sequence

import pytest

from conclave.platform.expressions.manager.category import (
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


def _categories_tree(names: Sequence[str] = 'abcd') -> ExpressionsCategoryNode:
    def build_subtree(to: ExpressionsCategoryNode, depth: int = 4) -> None:
        if depth <= 0:
            return

        for name in names:
            node = ExpressionsCategoryNode(name)
            to.attach_node(node)
            build_subtree(node, depth - 1)

    root = ExpressionsCategoryNode('root')
    build_subtree(root)
    return root


@pytest.fixture
def categories_tree() -> ExpressionsCategoryNode:
    return _categories_tree()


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

    def test_relative_path_type_checking(self) -> None:
        node = ExpressionsCategoryNode('root')

        with pytest.raises(TypeError, match='`ancestor` must be an instance of'):
            node.get_relative_path(1)  # type: ignore[arg-type]

    def test_get_node(self, categories_tree: ExpressionsCategoryNode) -> None:
        assert categories_tree.get_node(()) is categories_tree
        assert categories_tree.get_node(('a',)) is categories_tree.children['a']
        assert categories_tree.get_node(('a', 'b')) is categories_tree.children['a'].children['b']
        assert categories_tree.get_node(('non_existing_node',)) is None

    def test_get_node_type_checks(self) -> None:
        node = ExpressionsCategoryNode(node_id='root')

        with pytest.raises(TypeError, match='Path must be a tuple/list of strings, not'):
            node.get_node(123)  # type: ignore[arg-type]

        with pytest.raises(TypeError, match='Path must be a tuple/list of strings, but node at'):
            node.get_node([123])  # type: ignore[arg-type]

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
    def test_direct_node_creation_type_checks(self) -> None:
        with pytest.raises(TypeError, match='Category ID must be a string'):
            ExpressionsCategoryNode(123)  # type: ignore[arg-type]

        with pytest.raises(TypeError, match='Category info must be an instance of'):
            ExpressionsCategoryNode('123', info=123)  # type: ignore[arg-type]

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
            'root',
            info=ExpressionsCategoryInfo(name='name', description='description'),
        )

        with pytest.raises(RuntimeError, match='already defined'):
            root.define_node((), ExpressionsCategoryInfo(name='name', description='description'))


class TestCategoryTreesMerging:
    def test_merging_into_itself(self) -> None:
        root = ExpressionsCategoryNode('root')

        with pytest.raises(RuntimeError, match='A category cannot be merged into itself.'):
            root.merge_from(root)

    def test_info_overriding_for_undefined_nodes(self) -> None:
        root = ExpressionsCategoryNode('root')
        node = root.create_node(('a',))

        root_info = ExpressionsCategoryInfo(name='root', description='root')
        another_root = ExpressionsCategoryNode('root', root_info)
        another_node_info = ExpressionsCategoryInfo(name='name', description='description')
        another_root.define_node(('a',), info=another_node_info)

        root.merge_from(another_root)

        assert root.info == root_info
        assert node.info == another_node_info

    def test_not_overriding_defined_nodes(self) -> None:
        info = ExpressionsCategoryInfo('root', description='description')
        root = ExpressionsCategoryNode('root', info=info)

        another_root = ExpressionsCategoryNode('root')

        root.merge_from(another_root)
        assert root.info is info

    def test_different_definitions(self) -> None:
        info = ExpressionsCategoryInfo(name='name', description='description')
        root = ExpressionsCategoryNode('root', info=info)

        another_info = ExpressionsCategoryInfo(name='another_name', description='another_desc')
        another_root = ExpressionsCategoryNode('root', info=another_info)

        with pytest.raises(RuntimeError, match='is already defined differently'):
            root.merge_from(another_root, skip_existing=False)

        root.merge_from(another_root)

        assert root.info is info

    def test_equal_definitions_are_ignored(self) -> None:
        info = ExpressionsCategoryInfo(name='name', description='description')
        root = ExpressionsCategoryNode('root', info=info)

        another_info = replace(info)
        another_root = ExpressionsCategoryNode('root', info=another_info)

        root.merge_from(another_root)

        assert root.info is info

    def test_non_existing_categories_are_created(self) -> None:
        root = ExpressionsCategoryNode('root')

        another_root = ExpressionsCategoryNode('another_root')
        info = ExpressionsCategoryInfo(name='name', description='description')
        another_root.define_node(('a',), info=info)

        root.merge_from(another_root)

        assert 'a' in root.children
        assert root.children['a'].info is info

    def test_merging_trees(self) -> None:
        tree_1 = _categories_tree()
        tree_2 = _categories_tree()

        a_last = tree_1.children['a'].children['a'].children['a'].children['a']
        initial_descendants = list(i.id for i in tree_1.descendants)

        a_last.merge_from(tree_2)
        result_descendants = list(i.id for i in a_last.descendants)

        assert initial_descendants == result_descendants
