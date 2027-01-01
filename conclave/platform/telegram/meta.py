from __future__ import annotations


__all__ = [
    'MetaError',
    'InvalidMetaIdentifierError',
    'MetaEncodeError',
    'MetaDecodeError',
    'Meta',
    'MetaEnvelope',
    'MetaFilter',
    'validate_meta_identifier',
    'extract_metas',
]

import re
import html
from typing import Any, Self, Final, Literal, ClassVar, Annotated
from collections.abc import Iterator, Sequence

from pydantic import Field, BaseModel, ConfigDict, AfterValidator
from aiogram.types import (
    Message,
    RichMessage,
    CallbackQuery,
    RichBlockUnion,
    RichBlockAnchor,
)
from aiogram.filters import Filter
from aiogram.utils.magic_filter import MagicFilter

from conclave.platform.telegram.exceptions import TelegramError
from conclave.platform.telegram.compact_encoder import (
    CompactFormatDecodeError,
    dumps_compact,
    loads_compact,
)


_META_IDENTIFIER_RE = re.compile(r'[a-zA-Z0-9_-]{1,128}')
META_PREFIX: Final = '--meta-'
type SOURCE = Message | CallbackQuery | RichMessage | Sequence[RichBlockUnion]


def _prefix(name: str) -> str:
    return f'{META_PREFIX}{name}'


class MetaError(TelegramError):
    """Base error for message meta."""


class InvalidMetaIdentifierError(MetaError, ValueError):
    """Raised when a meta identifier is not valid."""


class MetaEncodeError(MetaError):
    """Raised when metadata cannot be encoded."""


class MetaDecodeError(MetaError):
    """Raised when metadata cannot be decoded or validated."""


def validate_meta_identifier(identifier: str) -> str:
    """Validate a meta identifier.

    A meta identifier contains only `a-zA-Z0-9_-` chars and is 1-128 chars long.

    :param identifier: Identifier to validate.
    :return: The identifier unchanged.
    :raises InvalidMetaIdentifierError: If the identifier is not valid.
    """
    if not isinstance(identifier, str) or not _META_IDENTIFIER_RE.fullmatch(identifier):
        raise InvalidMetaIdentifierError(
            f'Meta identifier must contain only a-zA-Z0-9_- and be 1-128 chars long, '
            f'got {identifier!r}.',
        )
    return identifier


def iter_metadata_blocks(
    source: SOURCE,
    identifier: str | None = None,
) -> Iterator[RichBlockAnchor]:
    """Iterate over the meta anchors in a source.

    Only top-level anchors count. For a callback query, the anchors come from its message.

    :param source: Message, callback query, rich message or rich blocks.
    :param identifier: Meta identifier to match. If ``None``, any meta matches.
    :return: An iterator over the matching anchor blocks.
    """
    if isinstance(source, CallbackQuery):
        if not isinstance(source.message, Message):
            return
        source = source.message
    if isinstance(source, Message):
        if source.rich_message is None:
            return
        source = source.rich_message
    blocks = source.blocks if isinstance(source, RichMessage) else source

    prefix = META_PREFIX if identifier is None else f'{_prefix(identifier)}:'
    for block in blocks:
        if isinstance(block, RichBlockAnchor) and block.name.startswith(prefix):
            yield block


def extract_metas(source: SOURCE) -> list[MetaEnvelope]:
    """Extract all metas from a source as envelopes.

    :param source: Message, callback query, rich message or rich blocks.
    :return: Envelopes in the order of their anchors.
    :raises MetaDecodeError: If a meta anchor cannot be decoded.
    """
    return [MetaEnvelope.unpack(anchor.name) for anchor in iter_metadata_blocks(source)]


class MetaEnvelope(BaseModel):
    """Untyped meta: a meta identifier and its raw data.

    :param identifier: Meta identifier.
    :param fields: Decoded metadata.
    """

    identifier: Annotated[str, AfterValidator(validate_meta_identifier)]
    fields: dict[Any, Any] = Field(default_factory=dict)

    def pack(self) -> str:
        """Make an HTML anchor that holds this meta.

        :return: HTML anchor string.
        :raises MetaEncodeError: If the data cannot be encoded.
        """
        try:
            fields = self.model_dump(mode='json')
            encoded = dumps_compact(fields['fields'])
        except Exception as e:
            raise MetaEncodeError(f'Cannot encode meta {self.identifier!r}: {e}') from e

        anchor_name = html.escape(f'{_prefix(self.identifier)}:{encoded}', quote=True)
        return f'<a name="{anchor_name}"></a>'

    @classmethod
    def unpack(cls, data: str) -> MetaEnvelope:
        """Make an envelope from an anchor name.

        The anchor name has the format `--meta-{identifier}:<encoded data>`,
        without the HTML tag and HTML escape.

        :param data: Anchor name.
        :return: The meta envelope.
        :raises MetaDecodeError: If the anchor name has a wrong format, or its data cannot be
            decoded or is not a dict.
        """
        if not data.startswith(META_PREFIX):
            raise MetaDecodeError(f'Meta must start with {META_PREFIX!r}, got {data!r}.')

        name, sep, encoded = data[len(META_PREFIX) :].partition(':')
        if not sep:
            raise MetaDecodeError(f"Meta has no ':' after the identifier: {data!r}.")

        try:
            validate_meta_identifier(name)
        except InvalidMetaIdentifierError as e:
            raise MetaDecodeError(str(e)) from e

        try:
            fields = loads_compact(encoded)
        except CompactFormatDecodeError as e:
            raise MetaDecodeError(f'Cannot decode meta {name!r}: {e}') from e

        if not isinstance(fields, dict):
            raise MetaDecodeError(
                f'Meta {name!r} must hold a dict, got {type(fields).__name__!r}.',
            )
        return cls(identifier=name, fields=fields)


class Meta(BaseModel):
    """Base model for typed message meta.

    Each subclass must give a meta identifier in its class definition, for example
    ``class OrderMeta(Meta, identifier='order')``. Fields of the subclass form the meta data.
    """

    model_config = ConfigDict(extra='allow')
    identifier: ClassVar[str] = ''

    def __init_subclass__(cls, **kwargs: Any) -> None:
        identifier = kwargs.pop('identifier', None)
        if not identifier:
            raise InvalidMetaIdentifierError(
                f'Not empty meta identifier required. Example: '
                f"`class {cls.__name__}(Meta, identifier='my_meta'): ...`",
            )

        cls.identifier = validate_meta_identifier(identifier)
        super().__init_subclass__(**kwargs)

    def model_post_init(self, context: Any, /) -> None:
        validate_meta_identifier(self.identifier)

    def to_envelope(self) -> MetaEnvelope:
        """Convert this meta to an envelope.

        :return: An envelope with the meta identifier and dumped fields.
        :raises MetaEncodeError: If the meta cannot be dumped.
        """
        try:
            data = self.model_dump(mode='json')
        except Exception as e:
            raise MetaEncodeError(f'Cannot dump {self.__class__.__name__!r} meta: {e}') from e
        return MetaEnvelope(identifier=self.identifier, fields=data)

    @classmethod
    def from_envelope(cls, envelope: MetaEnvelope) -> Self:
        """Validate an envelope as an instance of this meta.

        :param envelope: Envelope to validate.
        :return: A validated meta.
        :raises MetaDecodeError: If the identifier does not match or the data is not valid.
        """
        if envelope.identifier != cls.identifier:
            raise MetaDecodeError(
                f'Envelope meta identifier ({envelope.identifier!r}) does not match '
                f'{cls.__name__!r} meta identifier ({cls.identifier!r}).',
            )

        try:
            return cls.model_validate(envelope.fields)
        except Exception as e:
            raise MetaDecodeError(f'Cannot validate {cls.__name__!r} meta: {e}') from e

    def pack(self) -> str:
        """Make an HTML anchor that holds this meta.

        :return: HTML anchor string.
        :raises MetaEncodeError: If the meta cannot be encoded.
        """
        return self.to_envelope().pack()

    @classmethod
    def unpack(cls, source: SOURCE | str) -> Self | None:
        """Extract this meta from a source.

        For a callback query, the meta is taken from its message.
        A string is the full anchor name, `--meta-{identifier}:<encoded data>`,
        without HTML escape.
        The first meta with this identifier wins.

        :param source: Message, callback query, rich message, rich blocks or an anchor name.
        :return: A validated meta, or ``None`` if the source has no such meta.
        :raises MetaDecodeError: If the meta is found, but cannot be decoded or validated.
        """
        if isinstance(source, str):
            if not source.startswith(f'{_prefix(cls.identifier)}:'):
                return None
            name = source
        else:
            anchor = next(iter_metadata_blocks(source, cls.identifier), None)
            if anchor is None:
                return None
            name = anchor.name

        return cls.from_envelope(MetaEnvelope.unpack(name))

    @classmethod
    def filter(cls, rule: MagicFilter | None = None, in_reply: bool = False) -> MetaFilter:
        """Make an aiogram filter for this meta.

        :param rule: Magic filter rule to check the meta with.
        :return: A filter that passes messages with a matching meta.
        """
        return MetaFilter(meta=cls, rule=rule, in_reply=in_reply)


class MetaFilter(Filter):
    """Extract a typed meta from a message and check it."""

    def __init__(
        self,
        *,
        meta: type[Meta],
        rule: MagicFilter | None = None,
        in_reply: bool = False,
    ) -> None:
        self.meta = meta
        self.rule = rule
        self.in_reply = in_reply

    async def __call__(self, message: Message) -> Literal[False] | dict[str, Any]:
        if not isinstance(message, Message):
            return False

        message = message if not self.in_reply else message.reply_to_message

        if not isinstance(message, Message):
            return False

        meta = self.meta.unpack(message)
        if meta is None:
            return False

        if self.rule is None or self.rule.resolve(meta):
            return {'meta': meta}
        return False
