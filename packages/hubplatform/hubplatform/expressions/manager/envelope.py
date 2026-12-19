from __future__ import annotations

from dataclasses import dataclass

from hubplatform.expressions.definition import ExpressionDefinition

from .category import ExpressionsCategoryNode
from .situation import SituationNode


@dataclass(frozen=True)
class ExpressionEnvelope:
    expression: ExpressionDefinition
    call_key: str
    situations: tuple[SituationNode, ...]
    """Situations the expression is registered in, without duplicates. Not empty."""

    category: ExpressionsCategoryNode | None = None
