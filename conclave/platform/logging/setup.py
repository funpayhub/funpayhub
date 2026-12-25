from __future__ import annotations


__all__ = ['console_formatter', 'setup_logging']

import os
import sys
import logging
from typing import TextIO
from collections.abc import Mapping

from conclave.platform.i18n import Translator

from .colors import ColorDepth
from .formatters import TTYFormatter, FileFormatter, ColoredTTYFormatter


def console_formatter(
    translator: Translator | None,
    stream: TextIO,
    env: Mapping[str, str] = os.environ,
) -> logging.Formatter:
    """Picks the formatter that fits the console ``stream``.

    - A terminal with colors: :class:`ColoredTTYFormatter`.
    - A terminal without colors: :class:`TTYFormatter`.
    - Not a terminal (a pipe, a file, a service manager) or a ``dumb`` terminal: lines can't
      be rewritten there, so :class:`FileFormatter`.
    """
    depth = ColorDepth.detect(stream, env)
    if depth is not ColorDepth.NONE:
        return ColoredTTYFormatter(translator, color_depth=depth)
    if stream.isatty() and env.get('TERM') != 'dumb':
        return TTYFormatter(translator)
    return FileFormatter(translator)


def setup_logging(translator: Translator) -> None:
    """Sets up the root logger: INFO and above to the console, everything to ``app.log``."""
    root = logging.getLogger()
    root.setLevel(logging.DEBUG)
    root.handlers.clear()

    console = logging.StreamHandler(sys.stdout)
    console.setLevel(logging.INFO)
    console.setFormatter(console_formatter(translator, console.stream))

    file = logging.FileHandler('app.log', encoding='utf-8')
    file.setLevel(logging.DEBUG)
    file.setFormatter(FileFormatter())

    root.addHandler(console)
    root.addHandler(file)
