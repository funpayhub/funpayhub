from __future__ import annotations


__all__ = [
    'AddCommand',
]
from conclave.platform.telegram.ui import SessionCallbackData


class AddCommand(SessionCallbackData, identifier='add_funpay_command'):
    pass
