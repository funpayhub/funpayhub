from __future__ import annotations


__all__ = [
    'ExpressionDefinition',
    'ExpressionCallResult',
    'ExpressionRenderer',
    'Expression',
    'expression',
    'extract_expression_definition',
]

import inspect
import functools
from typing import Any, Protocol, Sequence, ParamSpec, runtime_checkable
from dataclasses import dataclass
from collections.abc import Mapping, Callable, Awaitable

from eventry.asyncio.callable_wrappers import CallableWrapper

from .docs import ExpressionDocs
from .traits import Trait, TraitsContainer
from .fragments import Fragment, EvaluatedPart


_P = ParamSpec('_P')


@runtime_checkable
class ExpressionProto(Protocol[_P]):
    async def __call__(self, _c: Any, /, *_a: _P.args, **_kw: _P.kwargs) -> Any:
        pass


@runtime_checkable
class ExpressionWithRendererProto(ExpressionProto[_P], Protocol[_P]):
    async def render(self, _c: Any, _v: Any, /, *_a: _P.args, **_kw: _P.kwargs) -> str | Fragment:
        pass


type Expression = ExpressionProto[Any] | type[ExpressionProto[Any]]


class ExpressionDefinition:
    """An expression with its docs and the trait types it requires.

    Can be created directly or via :func:`expression` decorator.

    :param call: A callable object, that evaluates an expression. Either:

        - an async function. It is called with the
          :class:`~conclave.platform.expressions.traits.TraitsContainer` as the first argument,
          then with the arguments passed by the user:
          ``$round(2.5, 1)`` calls ``round(traits_container, 2.5, 1)``.
          A result then converts to string using `str()`, unless it is an instance
          of :class:`Fragment`.
        - a class with an async ``__call__`` method and, optionally, an async ``render``
          method. It is instantiated on every call with the user-passed arguments passed to
          ``__init__``, then ``__call__(traits_container)`` returns the value and
          ``render(traits_container, value)``, if defined, turns it into a string.
          Without ``render`` method, the result of ``__call__`` converts to string using `str()`,
          unless it is an instance of :class:`Fragment`.

        Both can also request objects from the manager's context by parameter name.

    :param docs: Expression documentation.
        Must be an instance of :class:`~conclave.platform.expressions.docs.ExpressionDocs`.
    :param requirements: Trait types an expression requires. Redundant requirements,
        which are base classes of other required traits, are dropped.
    """

    def __init__(
        self,
        call: Expression,
        docs: ExpressionDocs,
        requirements: frozenset[type[Trait]] = frozenset(),
    ) -> None:
        for trait_type in requirements:
            if not isinstance(trait_type, type) or not issubclass(trait_type, Trait):
                raise TypeError(
                    f'Expression requires {trait_type!r}, which is not a subclass of `Trait`.',
                )

        if not isinstance(docs, ExpressionDocs):
            raise TypeError(
                f'Expression docs must be an instance of `ExpressionDocs`, not {type(docs)}.',
            )

        self._call = call
        self._docs = docs
        self._requirements = frozenset(
            cls
            for cls in requirements
            if not any(issubclass(other, cls) for other in requirements if other is not cls)
        )

        self._is_class = False
        self._wrapped_init: CallableWrapper[None] | None = None
        self._wrapped_renderer: CallableWrapper[str | Fragment] | None = None
        if isinstance(self._call, type):
            self._is_class = True
            self._wrapped = CallableWrapper(self._call.__call__)
            self._wrapped_init = CallableWrapper(self._call.__init__)
            if hasattr(self._call, 'render') and inspect.iscoroutinefunction(
                getattr(self._call, 'render'),
            ):
                self._wrapped_renderer = CallableWrapper(getattr(self._call, 'render'))
        else:
            self._wrapped = CallableWrapper(self._call)

    @property
    def call(self) -> Expression:
        """An original callable object, that evaluates an expression."""
        return self._call

    @property
    def docs(self) -> ExpressionDocs:
        """Expression documentation."""
        return self._docs

    @property
    def requirements(self) -> frozenset[type[Trait]]:
        """Trait types the expression requires."""
        return self._requirements

    async def execute(
        self,
        args: Sequence[Any],
        kwargs: Mapping[str, Any],
        traits: TraitsContainer,
        di: Mapping[str, Any],
    ) -> ExpressionCallResult:
        """Calls the expression once and returns its raw result as :class:`ExpressionCallResult`.

        The result is not rendered yet: render it with :meth:`ExpressionCallResult.render`.

        :param args: Positional arguments of the call, e.g. ``(2.5, 1)`` for ``$round(2.5, 1)``.
        :param kwargs: Keyword arguments of the call, e.g. ``{'digits': 1}`` for
            ``$round(2.5, digits=1)``.
        :param traits: Traits container. It is passed to the expression and kept in the
            result for its renderer.
        :param di: Objects the expression can request by parameter name.
        :return: The value returned by the expression, wrapped with :class:`ExpressionCallResult`.
        """
        instance: Any = None
        if self._is_class and self._wrapped_init is not None:
            instance = object.__new__(self.call)  # type: ignore[arg-type]
            call_args, call_kwargs = self._wrapped_init.collect_args(
                args=[instance, *args],
                kwargs=kwargs,
            )
            self.call.__init__(*call_args, **call_kwargs)  # type: ignore[misc]
            value = await self._wrapped(args=[instance, traits], data=di, to_thread=False)
        else:
            value = await self._wrapped(
                args=[traits, *args],
                data={**kwargs, **di},
                to_thread=False,
            )

        renderer: ExpressionRenderer | None = None
        if self._wrapped_renderer is not None:
            renderer = functools.partial(self._call_renderer, self._wrapped_renderer, instance)
        return ExpressionCallResult(value=value, traits=traits, renderer=renderer)

    @staticmethod
    async def _call_renderer(
        wrapped_renderer: CallableWrapper[str | Fragment],
        instance: Any,
        traits: TraitsContainer,
        value: Any,
        di: Mapping[str, Any],
    ) -> Any:
        return await wrapped_renderer(args=[instance, traits, value], data=di, to_thread=False)

    def check_requirements(self, *traits: Trait | type[Trait]) -> bool:
        """Checks whether passed traits or trait types satisfy the expression requirements.

        :param traits: :class:`~conclave.platform.expressions.traits.Trait` instances or subclasses.
        """
        trait_types = set(trait if isinstance(trait, type) else type(trait) for trait in traits)
        for req in self.requirements:
            for trait_type in trait_types:
                if issubclass(trait_type, req):
                    break
            else:
                return False
        return True

    def _covers(self, other: ExpressionDefinition) -> bool:
        return all(
            any(issubclass(mine, theirs) for mine in self.requirements)
            for theirs in other.requirements
        )

    def is_more_specific(self, other: ExpressionDefinition) -> bool:
        """Checks whether this expression's requirements are more specific than ``other``'s.

        They are more specific if every requirement of ``other`` is matched by a requirement
        of this expression, by the same trait or a subclass of it, and not the other way
        around. For example, ``{UserTrait}`` is more specific than ``{}``, and
        ``{UserTrait, OrderTrait}`` and ``{PremiumUserTrait}`` are more specific than
        ``{UserTrait}``, if ``PremiumUserTrait`` is a subclass of ``UserTrait``.

        :param other: The expression to compare with.
        :return: ``True`` if this expression is more specific. ``False`` if ``other`` is,
            if their requirements are equal, or if they can't be compared, such as
            ``{UserTrait}`` and ``{OrderTrait}``.
        """
        return self._covers(other) and not other._covers(self)


type ExpressionRenderer = Callable[[TraitsContainer, Any, Mapping[str, Any]], Awaitable[Any]]
"""
Renders the value of a call: ``renderer(traits, value, di)``.
Must return a string or a ``Fragment``.
"""


@dataclass(frozen=True, slots=True)
class ExpressionCallResult:
    """Raw result of an expression call with its renderer and traits container."""

    value: Any
    """The value returned by the expression."""

    traits: TraitsContainer
    """The traits the expression was called with. The value is rendered with them too."""

    renderer: ExpressionRenderer | None = None
    """The renderer of the expression, ``None`` if it has no renderer."""

    async def render(self, di: Mapping[str, Any]) -> EvaluatedPart:
        """Converts the value into a part of the evaluated string.

        - With a renderer, its result is used. It must be a string or a ``Fragment``.
        - Without a renderer, a ``Fragment`` is kept as-is and any other value is converted
          with ``str()``.
        """
        if self.renderer is None:
            if isinstance(self.value, Fragment):
                return self.value
            return str(self.value)

        rendered = await self.renderer(self.traits, self.value, di)
        if not isinstance(rendered, (str, Fragment)):
            raise TypeError(
                'Expression renderer must return a string or a `Fragment`, '
                f'not {type(rendered).__name__}.',
            )
        return rendered


def expression[T: Expression](
    *requires: type[Trait],
    docs: ExpressionDocs | None = None,
) -> Callable[[T], T]:
    """Makes a function or class an expression.

    Creates an :class:`ExpressionDefinition` and stores it in the
    ``__conclave_expression_definition__`` attribute of the decorated object, where
    :func:`extract_expression_definition` finds it. The object itself is not changed
    otherwise.

    Example::

        @expression(UserTrait, docs=ExpressionDocs(name='Имя', overview='Имя пользователя'))
        async def username(traits: TraitsContainer) -> str:
            return traits[UserTrait].username


        @expression(UserTrait, docs=ExpressionDocs(name='ID', overview='ID пользователя')
        class UserID:
            async def __call__(self, traits: TraitsContainer) -> str:
                return str(traits[UserTrait].id)

    :param requires: Trait types the expression requires.
    :param docs: Documentation of the expression. If ``None``, uses a placeholder.
    """

    def inner(expression_obj: T) -> T:
        definition = ExpressionDefinition(
            call=expression_obj,
            requirements=frozenset(requires),
            docs=docs
            if docs is not None
            else ExpressionDocs(
                name='Без имени',
                overview='Описание к этому выражению еще не написали :(',
            ),
        )
        setattr(expression_obj, '__conclave_expression_definition__', definition)
        return expression_obj

    return inner


def extract_expression_definition(obj: object) -> ExpressionDefinition:
    """Returns the expression definition of an object.

    Accepts either an :class:`ExpressionDefinition`, which is returned as is, or an object
    decorated with :func:`expression`, whose stored definition is returned.

    :param obj: A definition or a decorated function or class.
    :return: The definition.
    :raises ValueError: If ``obj`` is neither a definition nor decorated with
        :func:`expression`.
    """
    if isinstance(obj, ExpressionDefinition):
        return obj
    definition = getattr(obj, '__conclave_expression_definition__', None)
    if not isinstance(definition, ExpressionDefinition):
        raise ValueError(f'{obj} was not wrapped with `@expression` decorator.')
    return definition
