from __future__ import annotations


__all__ = ['MenuMetas']

from typing import Any, overload
from collections.abc import Mapping, Iterator

from conclave.platform.telegram.meta import Meta, MetaEnvelope
from conclave.platform.telegram.ui.exceptions import DuplicateMetaError


class MenuMetas:
    """Ordered container of menu metas, keyed by meta identifier."""

    def __init__(self) -> None:
        self._metas: dict[str, MetaEnvelope] = {}

    def __iter__(self) -> Iterator[MetaEnvelope]:
        return iter(self._metas.values())

    @overload
    def add(self, meta: Meta | MetaEnvelope, /) -> None: ...

    @overload
    def add(self, name: str, data: Mapping[Any, Any], /) -> None: ...

    def add(
        self,
        meta: Meta | MetaEnvelope | str,
        data: Mapping[Any, Any] | None = None,
        /,
    ) -> None:
        """Add a meta.

        Give a meta or an envelope, or give a meta identifier and its data.

        :raises DuplicateMetaError: If a meta with the same identifier is already present.
        """
        if isinstance(meta, Meta):
            envelope = meta.to_envelope()
        elif isinstance(meta, MetaEnvelope):
            envelope = meta
        else:
            envelope = MetaEnvelope(identifier=meta, fields=dict(data or {}))

        if envelope.identifier in self._metas:
            raise DuplicateMetaError(f'Meta {envelope.identifier!r} is already present.')
        self._metas[envelope.identifier] = envelope

    def get(self, name: str) -> MetaEnvelope | None:
        """Get a meta by its identifier.

        :return: The meta envelope, or ``None`` if not found.
        """
        return self._metas.get(name)

    def remove(self, name: str) -> MetaEnvelope | None:
        """Remove a meta by its identifier.

        :return: The removed meta envelope, or ``None`` if not found.
        """
        return self._metas.pop(name, None)
