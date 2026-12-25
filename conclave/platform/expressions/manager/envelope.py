from __future__ import annotations

from dataclasses import dataclass

from conclave.platform.expressions.traits import Trait
from conclave.platform.expressions.definition import ExpressionDefinition

from .category import ExpressionsCategoryNode
from .situation import SituationNode


@dataclass(frozen=True)
class ExpressionEnvelope:
    expression: ExpressionDefinition
    call_key: str
    situations: tuple[SituationNode, ...]
    """Situations the expression is registered in, without duplicates. Not empty."""

    category: ExpressionsCategoryNode | None = None

    def check_requirements(self, *traits: Trait | type[Trait]) -> bool:
        """Shortcut for :meth:`ExpressionDefinition.check_requirements` of the expression."""
        return self.expression.check_requirements(*traits)

    def is_more_specific(self, other: ExpressionEnvelope) -> bool:
        """Shortcut for :meth:`ExpressionDefinition.is_more_specific` of the expressions."""
        return self.expression.is_more_specific(other.expression)
