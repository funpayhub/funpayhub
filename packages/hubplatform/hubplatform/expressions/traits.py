from __future__ import annotations


__all__ = ['Trait', 'TraitsContainer']

from collections.abc import Iterator


class Trait:
    """Traits base class."""

    pass


class TraitsContainer:
    """Immutable collection of :class:`Trait` instances with lookup by type.

    Traits are passed to the constructor and kept in the given order.

    Lookup is polymorphic: asking for a trait type also matches instances of its
    subclasses. When several instances match, the one whose class is closest to the
    requested type wins; among equally close ones, the one passed first wins.

    Supported operations:

    * ``container[SomeTrait]`` returns the best matching trait. Raises
      :class:`KeyError` if there is none and :class:`TypeError` if ``SomeTrait``
      is not a subclass of :class:`Trait`.
    * ``SomeTrait in container`` checks whether any stored trait is an instance of
      ``SomeTrait``. Unlike ``container[SomeTrait]``, returns ``False`` instead of
      raising when ``SomeTrait`` is not a subclass of :class:`Trait`.
    * ``iter(container)`` yields all traits in the order they were passed.
    * ``len(container)`` returns the number of stored traits.
    """

    def __init__(self, *traits: Trait) -> None:
        self._traits = traits

    def __getitem__[T: Trait](self, trait_type: type[T]) -> T:
        candidates = self.get_all_candidates(trait_type)
        if not candidates:
            raise KeyError(f'There is no {trait_type.__qualname__} in the container.')
        return min(candidates, key=lambda i: type(i).__mro__.index(trait_type))

    def __contains__(self, trait_type: type[Trait]) -> bool:
        if not isinstance(trait_type, type) or not issubclass(trait_type, Trait):
            return False

        return bool(self.get_all_candidates(trait_type))

    def __iter__(self) -> Iterator[Trait]:
        return iter(self._traits)

    def __len__(self) -> int:
        return len(self._traits)

    def get_all_candidates[T: Trait](self, trait_type: type[T]) -> tuple[T, ...]:
        """Return every stored trait that is an instance of ``trait_type``.

        Subclass instances are included. Order matches insertion order; the result
        is empty if nothing matches.

        :raises TypeError: If ``trait_type`` is not a subclass of :class:`Trait`.
        """
        if not isinstance(trait_type, type) or not issubclass(trait_type, Trait):
            raise TypeError(f'{trait_type!r} is not a subclass of `Trait`.')

        return tuple(i for i in self._traits if isinstance(i, trait_type))

    @property
    def traits(self) -> tuple[Trait, ...]:
        """All stored traits in insertion order."""
        return self._traits
