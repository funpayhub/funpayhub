from __future__ import annotations


__all__ = ['TelegramError']


from conclave.platform.exceptions import PlatformError


class TelegramError(PlatformError): ...
