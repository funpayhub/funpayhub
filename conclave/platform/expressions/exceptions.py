from __future__ import annotations

from typing import TYPE_CHECKING
from collections.abc import Sequence

from conclave.platform.exceptions import HubPlatformError


if TYPE_CHECKING:
    from .manager.envelope import ExpressionEnvelope


class ExpressionError(HubPlatformError): ...


class ExpressionExecutionError(ExpressionError):
    def __init__(self, expression_id: str, message: str | None = None) -> None:
        if message is None:
            message = f'An unexpected error occurred while executing expression {expression_id!r}.'
        self.expression_id = expression_id
        super().__init__(message)


class UnknownExpressionError(ExpressionExecutionError):
    """No expression with this call key is available for the traits of the evaluation."""

    def __init__(self, expression_id: str) -> None:
        super().__init__(
            expression_id,
            f'Expression {expression_id!r} is not available for these traits.',
        )


class AmbiguousExpressionError(ExpressionExecutionError):
    """Several expressions with this call key are available for the traits of the evaluation,
    and none of them is more specific than all the others."""

    def __init__(self, expression_id: str, candidates: Sequence[ExpressionEnvelope]) -> None:
        self.candidates = tuple(candidates)
        requirements = '; '.join(
            ', '.join(sorted(t.__qualname__ for t in i.expression.requirements)) or 'nothing'
            for i in self.candidates
        )
        super().__init__(
            expression_id,
            f'Expression {expression_id!r} is ambiguous for these traits: it is registered with '
            f'requirements ({requirements}), and none of them is more specific than the others.',
        )
