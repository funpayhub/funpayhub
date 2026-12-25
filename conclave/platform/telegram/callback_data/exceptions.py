from __future__ import annotations


__all__ = [
    'CallbackDataError',
    'CallbackDataUnpackError',
    'CallbackDataPackError',
    'InvalidCallbackDataFormatError',
    'CallbackIdentifierMismatchError',
    'BadCallbackIdentifierError',
    'NotSerializableValueError',
    'CallbackDataTooLongError',
]


from conclave.platform.telegram.exceptions import TelegramError


class CallbackDataError(TelegramError): ...


class CallbackDataUnpackError(CallbackDataError):
    """Raised when callback data cannot be parsed or validated."""


class CallbackDataPackError(CallbackDataError):
    """Raised when a callback payload cannot be serialized."""


class InvalidCallbackDataFormatError(CallbackDataUnpackError):
    """Raised when callback data uses not valid wire format."""


class CallbackIdentifierMismatchError(CallbackDataUnpackError):
    """Raised when an envelope identifier differs from the target model identifier."""


class BadCallbackIdentifierError(CallbackDataError):
    """Raised when a callback identifier does not match the re `[a-zA-Z0-9\\._-]`."""


class NotSerializableValueError(CallbackDataPackError):
    """Raised when a value is unsupported by the positional serializer."""


class CallbackDataTooLongError(CallbackDataPackError):
    """Raise when a total callback string is longer then 64 bytes
    (only for positional callbacks).
    """
