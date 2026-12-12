from __future__ import annotations

from dataclasses import dataclass

from hubplatform.expressions.definition import ExpressionDefinition

from .category import ExpressionsCategoryNode
from .situation import SituationNode


@dataclass(frozen=True)
class ExpressionEnvelope:
    expression: ExpressionDefinition
    call_key: str
    situation: SituationNode
    category: ExpressionsCategoryNode | None = None
