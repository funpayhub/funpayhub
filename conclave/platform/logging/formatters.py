from __future__ import annotations


__all__ = [
    'LEVEL_EMOJIS',
    'LEVEL_NAMES',
    'FileFormatter',
    'TTYFormatter',
    'ColoredTTYFormatter',
]

import shutil
import logging

from conclave.platform.i18n import Translator

from .colors import RGB, ColorDepth
from .rendering import (
    RED,
    CYAN,
    GREEN,
    WHITE,
    YELLOW,
    MAGENTA,
    Painter,
    sanitize,
    visible_width,
    format_message,
    terminal_width,
    render_exception,
    translate_message,
)


LEVEL_EMOJIS = {
    logging.DEBUG: '🔎',
    logging.INFO: '📘',
    logging.WARNING: '⚠️',
    logging.ERROR: '‼️',
    logging.CRITICAL: '🔥',
}
UNKNOWN_LEVEL_EMOJI = '📄'

LEVEL_NAMES = {
    logging.DEBUG: 'DBUG',
    logging.INFO: 'INFO',
    logging.WARNING: 'WARN',
    logging.ERROR: 'ERRR',
    logging.CRITICAL: 'CRIT',
}

# Dimmed backgrounds of the whole line, for terminals with at least 256 colors: (true color,
# 256 colors). The 256-color palette has no dim tinted colors: below its first step of 95
# there is only black and gray, and the dim tints would become the same gray. So it gets
# the darkest colors of its color cube.
INFO_BACKGROUND: tuple[RGB, RGB] = ((22, 52, 30), (0, 95, 0))
WARNING_BACKGROUND: tuple[RGB, RGB] = ((64, 52, 12), (95, 95, 0))
ERROR_BACKGROUND: tuple[RGB, RGB] = ((70, 20, 24), (95, 0, 0))

# The same for exception frames and stacks: darker. The color cube has nothing darker than
# the colors above except black, so with 256 colors they are a dark gray, without a tint.
INFO_TRACEBACK_BACKGROUND: tuple[RGB, RGB] = ((14, 34, 19), (28, 28, 28))
WARNING_TRACEBACK_BACKGROUND: tuple[RGB, RGB] = ((41, 34, 8), (28, 28, 28))
ERROR_TRACEBACK_BACKGROUND: tuple[RGB, RGB] = ((46, 13, 16), (28, 28, 28))

TIME_FORMAT = '%H:%M:%S'
FILE_TIME_FORMAT = '%d.%m.%Y %H:%M:%S'
_SUBSCRIPT_DIGITS = str.maketrans('0123456789', '₀₁₂₃₄₅₆₇₈₉')

# Moves the cursor up N lines to the start of the line and clears everything below it.
_REWRITE_PREVIOUS = '\033[{rows}A\r\033[J'


def _can_fill(text: str, columns: int) -> bool:
    """Whether the rest of the last terminal row of ``text`` can be filled with a background.

    It cannot if the text ends exactly at the right edge: the cursor then waits to wrap, and
    erasing to the end of the row would erase the last character.
    """
    width = visible_width(text)
    return width == 0 or width % columns != 0


class _BaseFormatter(logging.Formatter):
    def __init__(self, translator: Translator | None = None) -> None:
        super().__init__()
        self.translator = translator

    def _message(self, record: logging.LogRecord, painter: Painter) -> str:
        return format_message(
            translate_message(record.msg, self.translator),
            record.args,
            painter,
        )

    @staticmethod
    def _plugin_name(record: logging.LogRecord) -> str:
        plugin = getattr(record, 'plugin', None)
        if plugin is None:
            return ''
        return sanitize(str(plugin.manifest.name))

    @staticmethod
    def _component_name(record: logging.LogRecord) -> str:
        component_name = getattr(record, 'conclave_component', None)
        if not component_name:
            return ''
        return sanitize(str(component_name)) + ' component'

    @staticmethod
    def _exception(record: logging.LogRecord) -> BaseException | None:
        return record.exc_info[1] if record.exc_info else None


class FileFormatter(_BaseFormatter):
    """Plain text lines with full date and time, for log files.

    ``DD.MM.YYYY HH:MM:SS.mmm [LEVL] [logger name] [plugin name] message``, followed by the
    standard traceback, if any. There are no colors, emoji or escape sequences.
    """

    def format(self, record: logging.LogRecord) -> str:
        time = f'{self.formatTime(record, FILE_TIME_FORMAT)}.{int(record.msecs):03d}'
        level = LEVEL_NAMES.get(record.levelno, record.levelname)

        plugin = self._plugin_name(record)
        plugin_tag = f' [{plugin}]' if plugin else ''

        result = (
            f'{time} [{level:^6}] [{record.name}]{plugin_tag} {self._message(record, Painter())}'
        )
        if self._exception(record) is not None and record.exc_info:
            result += '\n' + sanitize(self.formatException(record.exc_info))
        if record.stack_info:
            result += '\n' + sanitize(self.formatStack(record.stack_info))
        return result


class TTYFormatter(_BaseFormatter):
    """Compact lines for a terminal, without colors.

    ``📘 HH:MM:SS₀₀₀ [I] [component] [plugin name] message``

    - The level is an emoji and its first letter.
    - The time has milliseconds in small (subscript) digits.
    - Without a component name, the last two parts of the logger name are shown after the
      plugin name (if any), in gray: ``📘 HH:MM:SS₀₀₀ [I] [plugin name] [telegram.ui] message``.
    - A message that repeats the previous one is not printed again. The previous line is
      rewritten instead: with a new time and a counter at the end, ``message (3)``. It uses
      cursor movement, so it works only if nothing else was printed to the terminal
      in between, and it is skipped for lines that may wrap and for records with exceptions.
    - Exceptions are rendered in a red frame (see :func:`.rendering.render_exception`).

    :param translator: Translator for translatable messages.
    :param fold_repeats: Whether to fold repeated messages.
    """

    def __init__(
        self,
        translator: Translator | None = None,
        *,
        fold_repeats: bool = True,
    ) -> None:
        super().__init__(translator)
        self.fold_repeats = fold_repeats

        self._painter = Painter()
        self._last_key: tuple[object, ...] | None = None
        self._last_rows = 0
        self._count = 0

    def format(self, record: logging.LogRecord) -> str:
        message = self._message(record, self._painter)
        exception = self._exception(record)

        if exception is not None or record.stack_info:
            self._forget_last()
            blocks = [self._with_background(record, self._line(record, message, count=1))]
            if exception is not None:
                frame = render_exception(exception, self._painter, terminal_width())
                blocks.append(self._with_background(record, frame, traceback=True))
            if record.stack_info:
                stack = self._painter.paint(sanitize(record.stack_info), dim=True)
                blocks.append(self._with_background(record, stack, traceback=True))
            return '\n'.join(blocks)

        key = (
            record.levelno,
            record.name,
            self._component_name(record),
            self._plugin_name(record),
            message,
        )
        repeated = self.fold_repeats and self._last_rows > 0 and key == self._last_key
        count = self._count + 1 if repeated else 1

        line = self._line(record, message, count)
        prefix = _REWRITE_PREVIOUS.format(rows=self._last_rows) if repeated else ''

        rows = self._rows(line) if self.fold_repeats else None
        if rows is None:
            self._forget_last()
        else:
            self._last_key, self._last_rows, self._count = key, rows, count
        return prefix + self._with_background(record, line)

    def _line(self, record: logging.LogRecord, message: str, count: int) -> str:
        painter = self._painter

        emoji = LEVEL_EMOJIS.get(record.levelno, UNKNOWN_LEVEL_EMOJI)
        milliseconds = f'{int(record.msecs):03d}'.translate(_SUBSCRIPT_DIGITS)
        time = painter.paint(self.formatTime(record, TIME_FORMAT) + milliseconds, dim=True)

        tags = ''
        component = self._component_name(record)
        if component:
            tags += ' ' + painter.paint(f'[{component}]', MAGENTA, bold=True)
        plugin = self._plugin_name(record)
        if plugin:
            tags += ' ' + painter.paint(f'[{plugin}]', CYAN, bold=True)
        if not component:
            logger_name = sanitize('.'.join(record.name.split('.')[-2:]))
            tags += ' ' + painter.gray(f'[{logger_name}]')

        counter = painter.paint(f' ({count})', dim=True) if count > 1 else ''
        return f'{emoji} {time} [{self._level(record)}]{tags} {message}{counter}'

    def _background(self, record: logging.LogRecord, *, traceback: bool = False) -> RGB | None:
        """Background color of the lines of the record, or ``None`` if it has no background.

        Only terminals with at least 256 colors have one, and debug records never do.

        :param traceback: Whether the color is for an exception frame or a stack: it is darker.
        """
        if self._painter.depth < ColorDepth.COLORS_256 or record.levelno < logging.INFO:
            return None

        if record.levelno >= logging.ERROR:
            colors = ERROR_TRACEBACK_BACKGROUND if traceback else ERROR_BACKGROUND
        elif record.levelno >= logging.WARNING:
            colors = WARNING_TRACEBACK_BACKGROUND if traceback else WARNING_BACKGROUND
        else:
            colors = INFO_TRACEBACK_BACKGROUND if traceback else INFO_BACKGROUND
        return colors[0] if self._painter.depth is ColorDepth.TRUECOLOR else colors[1]

    def _with_background(
        self,
        record: logging.LogRecord,
        line: str,
        *,
        traceback: bool = False,
    ) -> str:
        """Colors the background of the whole text by the level, if the terminal can show it.

        ``line`` may have several lines (a message, an exception frame). Lines that end exactly
        at the right edge of the terminal are not extended to the end of the row: erasing to
        the end of the row there could erase the last character.

        :param traceback: Whether ``line`` is an exception frame or a stack: it is darker.
        """
        background = self._background(record, traceback=traceback)
        if background is None:
            return line

        columns = terminal_width()
        return '\n'.join(
            self._painter.with_background(part, background, fill=_can_fill(part, columns))
            for part in line.split('\n')
        )

    def _level(self, record: logging.LogRecord) -> str:
        letter = record.levelname[:1].upper() or '?'
        painter = self._painter

        if record.levelno >= logging.CRITICAL:
            return painter.paint(letter, WHITE, bg=RED, bold=True)
        if record.levelno >= logging.ERROR:
            return painter.paint(letter, RED, bold=True)
        if record.levelno >= logging.WARNING:
            return painter.paint(letter, YELLOW, bold=True)
        if record.levelno >= logging.INFO:
            return painter.paint(letter, GREEN, bold=True)
        return painter.paint(letter, dim=True)

    def _forget_last(self) -> None:
        self._last_key = None
        self._last_rows = 0
        self._count = 0

    @staticmethod
    def _rows(text: str) -> int | None:
        """Number of terminal rows ``text`` takes, or ``None`` if it may wrap.

        Rewriting a line is only safe if the number of rows is certain: a wrong number would
        erase lines above or leave a copy of the old line.
        """
        columns = shutil.get_terminal_size((80, 24)).columns
        lines = text.split('\n')
        if any(visible_width(line) >= columns for line in lines):
            return None
        return len(lines)


class ColoredTTYFormatter(TTYFormatter):
    """Same as :class:`TTYFormatter`, but colored.

    Values of ``%`` arguments are colored: strings are green, numbers are cyan, ``True`` is
    green and ``False`` is red. The brackets of lists, tuples and dicts are yellow, cyan
    and red by nesting depth. The time is dimmed, and the level is colored.

    With 256 colors or more, the whole line has a dimmed background: green for info, yellow
    for warnings, red for errors and critical messages, and none for debug. The background
    is extended to the end of the row with the "erase to end of line" sequence, so the
    terminal must fill erased cells with the current background color (most do).
    The exception frame and the stack have it as well, but a bit darker.

    :param translator: Translator for translatable messages.
    :param color_depth: How many colors the terminal supports. Colors are reduced to it.
    :param fold_repeats: Whether to fold repeated messages.
    """

    def __init__(
        self,
        translator: Translator | None = None,
        *,
        color_depth: ColorDepth,
        fold_repeats: bool = True,
    ) -> None:
        super().__init__(
            translator,
            fold_repeats=fold_repeats,
        )
        self._painter = Painter(color_depth)
