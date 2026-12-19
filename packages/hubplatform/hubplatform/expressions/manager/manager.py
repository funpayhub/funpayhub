from __future__ import annotations


__all__ = [
    'ExpressionsManager',
    'EvaluationResult',
]

from typing import TYPE_CHECKING, Any
from dataclasses import replace, dataclass
from collections.abc import Mapping, Callable, Iterable, Sequence

from eventry.asyncio import Event
from eventry.asyncio.handler_manager.base import HandlerManagerAnyType

from ..syntax import Call, StringWithCalls, call_decoder
from ..traits import Trait, TraitsContainer
from .category import ExpressionsCategoryNode
from .envelope import ExpressionEnvelope
from .situation import SituationNode, SituationsGraph
from ..fragments import Fragment, EvaluatedPart, fragment_to_text
from ..definition import (
    Expression,
    ExpressionCallResult,
    ExpressionDefinition,
    extract_expression_definition,
)
from ..exceptions import (
    ExpressionError,
    UnknownExpressionError,
    AmbiguousExpressionError,
    ExpressionExecutionError,
)
from .routing.config import TRAITS_KEY
from .routing.router import ExpressionsManagerRouter
from .routing.dispatcher import ExpressionsManagerDispatcher


if TYPE_CHECKING:
    from eventry.asyncio.callable_wrappers import Handler


type Requirements = frozenset[type[Trait]]


@dataclass(frozen=True)
class EvaluationResult:
    parts: Sequence[EvaluatedPart]
    decoded: StringWithCalls
    errors: Sequence[ExpressionError] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, 'errors', tuple(self.errors))

        parts: list[EvaluatedPart] = []
        for part in self.parts:
            if isinstance(part, Fragment):
                parts.append(part)
            elif not isinstance(part, str):
                raise TypeError(
                    f'Evaluation result parts must be strings or fragments, '
                    f'not {type(part).__name__}.'
                )
            elif not part:
                continue
            elif parts and isinstance(parts[-1], str):
                parts[-1] += part
            else:
                parts.append(part)
        object.__setattr__(self, 'parts', tuple(parts))

    @property
    def has_fragments(self) -> bool:
        return any(isinstance(i, Fragment) for i in self.parts)

    @property
    def text(self) -> str:
        """The result as text: fragments are replaced with their text fallbacks."""
        return ''.join(fragment_to_text(i) for i in self.parts)

    def __str__(self) -> str:
        return self.text


class ExpressionsManager:
    def __init__(self, context: Mapping[str, Any] | None = None) -> None:
        self._expressions: dict[str, dict[Requirements, ExpressionEnvelope]] = {}
        self._context = context if context is not None else {}
        self._router = ExpressionsManagerRouter(name='hubplatform_expressions.root')
        self._dispatcher = ExpressionsManagerDispatcher(router=self._router, event_context=context)
        self._categories_tree = ExpressionsCategoryNode(node_id='root', can_be_attached=True)
        self._situations_graph = SituationsGraph()

    @property
    def traits_provider(self) -> HandlerManagerAnyType:
        return self._router.trait

    @property
    def situations_graph(self) -> SituationsGraph:
        return self._situations_graph

    @property
    def categories_tree(self) -> ExpressionsCategoryNode:
        return self._categories_tree

    @property
    def call_keys(self) -> tuple[str, ...]:
        return tuple(self._expressions)

    def get_registrations(self, call_key: str) -> tuple[ExpressionEnvelope, ...]:
        return tuple(self._expressions.get(call_key, {}).values())

    def add_expression(
        self,
        expression: Expression | ExpressionDefinition,
        call_key: str,
        category: tuple[str, ...] | list[str] = (),
        situations: str | Iterable[str] | None = None,
    ) -> None:
        """Registers an expression under ``call_key``.

        :param expression: An expression decorated with :func:`expression`, or its definition.
        :param call_key: The name the expression is called by.
        :param category: Path of the category to show the expression in.
        :param situations: ID of the situation the expression is available in, or IDs of
            several. ``None`` is the root situation.
        :raises ValueError: If ``situations`` is empty, or if an expression with the same
            requirements is already registered under ``call_key``.
        """
        definition = extract_expression_definition(expression)
        registered = self._expressions.setdefault(call_key, {})
        if definition.requirements in registered:
            raise ValueError(
                f'Expression {call_key!r} with requirements '
                f'({self._names(definition.requirements)}) is already registered.'
            )

        registered[definition.requirements] = ExpressionEnvelope(
            expression=definition,
            call_key=call_key,
            category=self._categories_tree.create_node(category) if category else None,
            situations=self._create_situations(situations),
        )

    def add_situations(
        self,
        expression: Expression | ExpressionDefinition,
        call_key: str,
        situations: str | Iterable[str],
    ) -> None:
        """Makes a registered expression available in more situations.

        The registration is replaced with a copy that has the new situations after the
        existing ones. Situations it already has are skipped, so calling this twice with the
        same situations changes nothing. An envelope obtained earlier is not updated: get
        it again with :meth:`get_registrations`.

        :param expression: The expression that was registered under ``call_key``.
        :param call_key: The name the expression is registered under.
        :param situations: ID of a situation or IDs of several.
        :raises ValueError: If ``situations`` is empty, or if ``expression`` is not registered
            under ``call_key``.
        """
        definition = extract_expression_definition(expression)
        envelope = self._expressions.get(call_key, {}).get(definition.requirements)
        if envelope is None or envelope.expression is not definition:
            raise ValueError(
                f'Expression {call_key!r} with requirements '
                f'({self._names(definition.requirements)}) is not registered.'
            )

        if isinstance(situations, str):
            situations = (situations,)
        new = self._create_situations(situations)
        known = set(envelope.situations)
        self._expressions[call_key][definition.requirements] = replace(
            envelope,
            situations=(*envelope.situations, *(i for i in new if i not in known)),
        )

    def _create_situations(self, ids: str | Iterable[str] | None) -> tuple[SituationNode, ...]:
        if ids is None:
            return (self._situations_graph.root,)
        if isinstance(ids, str):
            ids = (ids,)

        unique = tuple(dict.fromkeys(ids))
        if not unique:
            raise ValueError('An expression must be registered in at least one situation.')
        return tuple(self._situations_graph.create_situation(i) for i in unique)

    def register[T: Expression | ExpressionDefinition](
        self,
        *,
        call_key: str,
        category: tuple[str, ...] | list[str] = (),
        situations: str | Iterable[str] | None = None,
    ) -> Callable[[T], T]:
        def inner(expr: T) -> T:
            self.add_expression(
                expression=expr,
                call_key=call_key,
                category=category,
                situations=situations,
            )
            return expr

        return inner

    def select_expression(self, call_key: str, traits: TraitsContainer) -> ExpressionEnvelope:
        candidates = [
            envelope
            for envelope in self._expressions.get(call_key, {}).values()
            if envelope.expression.check_requirements(*traits)
        ]
        most_specific = [
            envelope
            for envelope in candidates
            if not any(
                other.expression.is_more_specific(envelope.expression) for other in candidates
            )
        ]

        if not most_specific:
            raise UnknownExpressionError(call_key)
        if len(most_specific) > 1:
            raise AmbiguousExpressionError(call_key, most_specific)
        return most_specific[0]

    async def collect_traits(self, event: Event) -> TraitsContainer:
        result = await self._dispatcher.propagate_event(event, additional_context={TRAITS_KEY: []})
        return TraitsContainer(*result.get(TRAITS_KEY, []))

    async def evaluate(
        self,
        string: str,
        event: Event | None = None,
        ignore_errors: bool = False,
    ) -> EvaluationResult:
        traits = await self.collect_traits(event) if event is not None else TraitsContainer()

        decoded = call_decoder.extract_calls(string)
        parts: list[EvaluatedPart] = []
        errors: list[ExpressionError] = []

        for i in decoded.decoded:
            if isinstance(i, str):
                parts.append(i)
                continue

            try:
                part = await self._evaluate_call(i, traits)
            except Exception as err:
                if not isinstance(err, ExpressionExecutionError):
                    new_e = ExpressionExecutionError(expression_id=i.name)
                    new_e.__cause__ = err
                    err = new_e
                if ignore_errors:
                    errors.append(err)
                    continue
                raise err
            parts.append(part)

        return EvaluationResult(parts=parts, errors=errors, decoded=decoded)

    async def _evaluate_call(self, call: Call, traits: TraitsContainer) -> EvaluatedPart:
        result = await self.execute_call(call, traits)
        try:
            return await result.render(self._context)
        except Exception as e:
            raise ExpressionExecutionError(
                expression_id=call.name,
                message=f'An error occurred while rendering the result of {call.name!r}.',
            ) from e

    async def execute_call(self, call: Call, traits: TraitsContainer) -> ExpressionCallResult:
        envelope = self.select_expression(call.name, traits)

        args = [await self.resolve_value(arg, traits) for arg in call.args]
        kwargs = {
            key: await self.resolve_value(value, traits) for key, value in call.kwargs.items()
        }

        try:
            return await envelope.expression.execute(args, kwargs, traits, self._context)
        except Exception as e:
            raise ExpressionExecutionError(
                expression_id=call.name,
                message=f'An error occurred while executing {call.name!r}.',
            ) from e

    async def resolve_value(self, value: Any, traits: TraitsContainer) -> Any:
        if isinstance(value, Call):
            return (await self.execute_call(value, traits)).value

        if isinstance(value, tuple):
            return tuple([await self.resolve_value(item, traits) for item in value])

        if isinstance(value, frozendict):
            return frozendict(
                {key: await self.resolve_value(item, traits) for key, item in value.items()}
            )

        return value

    def merge_from(
        self,
        *managers: ExpressionsManager,
        skip_existing_expressions: bool = True,
        skip_existing_trait_providers: bool = True,
        skip_existing_situations: bool = True,
        skip_existing_categories: bool = True,
    ) -> None:
        """Merges expressions, trait providers, situations and categories of other managers
        into this one.

        Situations and categories are copied into this manager's graph and tree, and merged
        expressions are linked to the copies, so nothing refers to another manager's nodes.
        Each ``skip_existing_*`` flag controls one of the four parts: with it, the first
        registration or definition wins; without it, a different one raises.

        The merge is atomic: on any error, this manager is left unchanged.
        """
        expressions = {k: v.copy() for k, v in self._expressions.items()}
        merged: list[tuple[str, Requirements, ExpressionEnvelope]] = []
        handlers = dict(self.traits_provider.handlers)
        new_handlers: list[Handler[Any]] = []

        for manager in managers:
            if manager is self:
                raise RuntimeError('A manager cannot be merged into itself.')

            for call_key, registered in manager._expressions.items():
                own = expressions.setdefault(call_key, {})
                for requirements, envelope in registered.items():
                    if requirements not in own:
                        own[requirements] = envelope
                        merged.append((call_key, requirements, envelope))
                    elif own[requirements].expression is envelope.expression:
                        union = self._with_situations_of(own[requirements], envelope)
                        if union is not own[requirements]:
                            own[requirements] = union
                            merged.append((call_key, requirements, union))
                    elif not skip_existing_expressions:
                        raise RuntimeError(
                            f'Expression {call_key!r} with requirements '
                            f'({self._names(requirements)}) is already registered.'
                        )

            for name, handler in manager.traits_provider.handlers.items():
                if name not in handlers:
                    handlers[name] = handler
                    new_handlers.append(handler)
                elif handlers[name] is not handler and not skip_existing_trait_providers:
                    raise RuntimeError(f'Trait provider {name!r} is already registered.')

        # Each merge leaves its structure unchanged when it fails. The graph is merged first
        # and restored if the tree merge fails after it.
        snapshot = self._situations_graph._snapshot()
        self._situations_graph.merge_from(
            *(i._situations_graph for i in managers), skip_existing=skip_existing_situations
        )
        try:
            self._categories_tree.merge_from(
                *(i._categories_tree for i in managers), skip_existing=skip_existing_categories
            )
        except Exception:
            self._situations_graph._restore(snapshot)
            raise

        for call_key, requirements, envelope in merged:
            expressions[call_key][requirements] = self._relink(envelope)

        for handler in new_handlers:
            self.traits_provider._register_handler(handler)
        self._expressions = expressions

    def _relink(self, envelope: ExpressionEnvelope) -> ExpressionEnvelope:
        """A copy of ``envelope`` from another manager, linked to this manager's situations and
        category with the same IDs and path."""
        category = envelope.category
        if category is not None:
            category = (
                self._categories_tree.create_node(category.path)
                if category.path
                else self._categories_tree
            )
        return replace(
            envelope,
            situations=self._create_situations(i.id for i in envelope.situations),
            category=category,
        )

    @staticmethod
    def _with_situations_of(
        envelope: ExpressionEnvelope, other: ExpressionEnvelope
    ) -> ExpressionEnvelope:
        """``envelope`` with the situations of ``other`` added to its own.

        Situations are compared by ID, as they may belong to different managers. If
        ``other`` adds nothing, ``envelope`` itself is returned.
        """
        known = {i.id for i in envelope.situations}
        added = tuple(i for i in other.situations if i.id not in known)
        if not added:
            return envelope
        return replace(envelope, situations=(*envelope.situations, *added))

    @staticmethod
    def _names(requirements: Requirements) -> str:
        return ', '.join(sorted(i.__qualname__ for i in requirements)) or 'nothing'
