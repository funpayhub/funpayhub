from __future__ import annotations

import pytest

from conclave.platform.expressions.traits import Trait, TraitsContainer


class TestTraitsContainer:
    def test_return_by_type(self) -> None:
        trait_type_a = type('A', (Trait,), {})
        trait_type_b = type('B', (Trait,), {})
        trait_type_c = type('C', (Trait,), {})

        trait_a = trait_type_a()
        trait_b = trait_type_b()
        trait_c = trait_type_c()

        container = TraitsContainer(trait_a, trait_b, trait_c)

        assert container[trait_type_a] is trait_a
        assert container[trait_type_b] is trait_b
        assert container[trait_type_c] is trait_c

    def test_raises_key_error_if_trait_does_not_exists(self) -> None:
        trait_type_a = type('A', (Trait,), {})
        container = TraitsContainer()

        with pytest.raises(KeyError):
            container[trait_type_a]

    def test_container_returns_most_close_instance(self) -> None:
        trait_type_a = type('A', (Trait,), {})
        trait_type_b = type('B', (trait_type_a,), {})

        trait_a, trait_b = trait_type_a(), trait_type_b()

        # traits order is important in this test
        container = TraitsContainer(trait_b, trait_a)

        assert container[trait_type_a] is trait_a
        assert container[trait_type_b] is trait_b

    def test_container_returns_first_if_types_are_equal(self) -> None:
        trait_type_a = type('A', (Trait,), {})

        trait_1, trait_2 = trait_type_a(), trait_type_a()
        container = TraitsContainer(trait_1, trait_2)

        assert container[trait_type_a] is trait_1

    def test_container_returns_all_candidates(self) -> None:
        trait_type_a = type('A', (Trait,), {})
        trait_type_b = type('B', (trait_type_a,), {})
        trait_type_c = type('C', (trait_type_a,), {})
        trait_type_d = type('D', (Trait,), {})
        trait_type_e = type('E', (Trait,), {})

        trait_a, trait_b, trait_c, trait_d = (
            trait_type_a(),
            trait_type_b(),
            trait_type_c(),
            trait_type_d(),
        )
        container = TraitsContainer(trait_a, trait_b, trait_c, trait_d)

        assert container.get_all_candidates(trait_type_a) == (trait_a, trait_b, trait_c)
        assert container.get_all_candidates(trait_type_d) == (trait_d,)
        assert container.get_all_candidates(Trait) == (trait_a, trait_b, trait_c, trait_d)
        assert container.get_all_candidates(trait_type_e) == tuple()
        assert container.get_all_candidates(int) == tuple()  # type: ignore[arg-type]

    def test_contains_method(self) -> None:
        trait_type_a = type('A', (Trait,), {})
        trait_type_b = type('B', (Trait,), {})

        container = TraitsContainer(trait_type_a())

        assert Trait in container
        assert trait_type_a in container
        assert trait_type_b not in container
        assert 123 not in container

    def test_len_method(self) -> None:
        container = TraitsContainer(Trait(), Trait(), Trait())
        assert len(container) == 3

    def test_iter_method(self) -> None:
        traits = [Trait(), Trait(), Trait()]
        container = TraitsContainer(*traits)

        assert all(i is j for i, j in zip(container, traits, strict=True))

    def test_traits_prop(self) -> None:
        traits = [Trait(), Trait(), Trait()]

        container = TraitsContainer(*traits)

        assert all(i is j for i, j in zip(container.traits, traits, strict=True))
