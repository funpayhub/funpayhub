from __future__ import annotations


__all__ = [
    'AddCommandCallback',
]
from conclave.platform.telegram.ui import SessionCallbackData


class AddCommandCallback(SessionCallbackData, identifier='add_funpay_command'):
    pass
