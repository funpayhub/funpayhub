from __future__ import annotations


__all__ = [
    'ExpressionDocs',
    'ArgDocs',
    'UsageExample',
]

from typing import Literal
from types import MappingProxyType
from collections.abc import Mapping, Sequence


class ExpressionDocs:
    """Documentation of an expression.

    :param name: Human-readable expression name (display name).
    :param overview: Expression overview (description).
    :param args_docs: Mapping of expression args documentation,
        where key is an argument name and value is an :class:`ArgDocs` object.
    :param usage_examples: Sequence of usage examples, where each item is
        a :class:`UsageExample` object.
    """

    def __init__(
        self,
        *,
        name: str,
        overview: str,
        args_docs: Mapping[str, ArgDocs] | None = None,
        usage_examples: Sequence[UsageExample] | None = None,
    ) -> None:
        self._name = name
        self._overview = overview
        self._arg_docs = dict(args_docs) if args_docs is not None else {}
        self._arg_docs_proxy = MappingProxyType(self._arg_docs)
        self._usage_examples = tuple(usage_examples) if usage_examples is not None else ()

    @property
    def name(self) -> str:
        """Human-readable expression name (display name)."""
        return self._name

    @property
    def overview(self) -> str:
        """Expression overview (description)."""
        return self._overview

    @property
    def args_docs(self) -> Mapping[str, ArgDocs]:
        """Mapping of expression args documentation,
        where key is an argument name and value is an :class:`ArgDocs` object.
        """
        return self._arg_docs_proxy

    @property
    def usage_examples(self) -> tuple[UsageExample, ...]:
        """Sequence of usage examples, where each item is a :class:`UsageExample` object."""
        return self._usage_examples


class UsageExample:
    """An expression usage example.

    :param example: Code example, e.g. ``$expression(arg1, arg2)``.
    :param description: Code example description.
    """

    def __init__(
        self,
        *,
        example: str,
        description: str,
    ) -> None:
        self._example = example
        self._description = description

    @property
    def example(self) -> str:
        """Code example, e.g. ``$expression(arg1, arg2)``."""
        return self._example

    @property
    def description(self) -> str:
        """Code example description."""
        return self._description


class ArgDocs:
    """Documentation of a single argument of an expression.

    :param name: Human-readable argument name (display name).
    :param key: Name of the parameter, used to pass the argument by name.
    :param overview: Argument overview (description).
    :param default: String representation of the default value of the argument.
        ``None``, if there is no default value, or you want to omit this field.
        Defaults to ``None``.
    :param possible_values: Explanation of the possible values of the argument. Either
        a string that describes them, or a mapping where each key is a string representation
        of a possible value and each value is its explanation.
        Defaults to empty mapping.
    :param kind: How the argument can be passed. One of:

        - ``'normal'`` - by position or by name.
        - ``'positional_only'`` - by position only.
        - ``'keyword_only'`` - by name only.

        Defaults to ``'normal'``.
    """

    def __init__(
        self,
        *,
        name: str,
        key: str,
        overview: str,
        default: str | None = None,
        possible_values: str | Mapping[str, str] = frozendict(),
        kind: Literal['normal', 'positional_only', 'keyword_only'] = 'normal',
    ) -> None:
        self._name = name
        self._key = key
        self._overview = overview
        self._default = default

        self._possible_values: str | Mapping[str, str]
        if isinstance(possible_values, str):
            self._possible_values = possible_values
        else:
            self._possible_values = {k: v for k, v in possible_values.items()}
        self._kind = kind

    @property
    def name(self) -> str:
        """Human-readable argument name (display name)."""
        return self._name

    @property
    def key(self) -> str:
        """Name of the parameter, used to pass the argument by name."""
        return self._key

    @property
    def overview(self) -> str:
        """Argument overview (description)."""
        return self._overview

    @property
    def default(self) -> str | None:
        """String representation of the default value of the argument."""
        return self._default

    @property
    def possible_values(self) -> str | Mapping[str, str]:
        """Explanation of the possible values of the argument. Either
        a string that describes them, or a mapping where each key is a string representation
        of a possible value and each value is its explanation.
        """
        return (
            self._possible_values
            if isinstance(self._possible_values, str)
            else MappingProxyType(self._possible_values)
        )

    @property
    def kind(self) -> Literal['normal', 'positional_only', 'keyword_only']:
        """How the argument can be passed. One of:

        - ``'normal'`` - by position or by name.
        - ``'positional_only'`` - by position only.
        - ``'keyword_only'`` - by name only.
        """
        return self._kind
