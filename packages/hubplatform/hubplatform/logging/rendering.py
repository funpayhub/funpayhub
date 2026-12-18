from __future__ import annotations


__all__ = [
    'GREEN',
    'RED',
    'CYAN',
    'YELLOW',
    'MAGENTA',
    'WHITE',
    'GRAY',
    'Painter',
    'sanitize',
    'visible_width',
    'terminal_width',
    'translate_message',
    'render_value',
    'format_message',
    'render_exception',
]

import re
import shutil
import linecache
import sysconfig
import traceback
import unicodedata
from pathlib import Path
from itertools import groupby
from collections.abc import Mapping, Sequence

from hubplatform.i18n import Translator, TranslatableMixin

from .colors import RGB, ColorDepth, ColorMapper


GREEN: RGB = (60, 220, 60)
RED: RGB = (255, 85, 85)
CYAN: RGB = (0, 215, 215)
YELLOW: RGB = (255, 215, 95)
MAGENTA: RGB = (215, 95, 215)
WHITE: RGB = (238, 238, 238)
GRAY: RGB = (127, 127, 127)

RESET = '\033[0m'

_CONTAINER_COLORS = (YELLOW, CYAN, RED)
_PLAIN_REPRS = (list.__repr__, tuple.__repr__, dict.__repr__)
_STDLIB = Path(sysconfig.get_paths()['stdlib']).resolve()
_REPEATED_FRAMES_SHOWN = 3

_SGR_RE = re.compile(r'\x1b\[[0-9;]*m')
_ESCAPE_RE = re.compile(
    r"""
    \x1b
    (?:
        \[[0-?]*[ -/]*[@-~]
        |
        \][^\x07\x1b]*(?:\x07|\x1b\\)
        |
        [PX^_][^\x1b]*(?:\x1b\\)
        |
        [@-_]
    )
    """,
    re.VERBOSE,
)
_CONTROL_RE = re.compile(r'[\x00-\x08\x0b-\x1f\x7f-\x9f]')
_PERCENT_RE = re.compile(
    r'%'
    r'(?:\((?P<key>[^)]+)\))?'
    r'(?P<flags>[#0\-+ ]*)'
    r'(?P<width>\*|\d+)?'
    r'(?P<precision>\.(?:\*|\d+)?)?'
    r'(?P<length>[hlL])?'
    r'(?P<conversion>[diouxXeEfFgGcrsa%])',
)


class Painter:
    """Wraps text in escape sequences of the colors a terminal supports.

    With ``ColorDepth.NONE``, every method returns the text as is, so the same code can
    build both colored and plain output.

    :param depth: How many colors the terminal can show.
    """

    def __init__(self, depth: ColorDepth = ColorDepth.NONE) -> None:
        self._depth = depth
        self._mapper = ColorMapper(depth)

    @property
    def depth(self) -> ColorDepth:
        """How many colors the terminal can show."""
        return self._depth

    @property
    def enabled(self) -> bool:
        """Whether this painter adds any escape sequences."""
        return self._depth is not ColorDepth.NONE

    def paint(
        self,
        text: str,
        fg: RGB | None = None,
        *,
        bg: RGB | None = None,
        bold: bool = False,
        dim: bool = False,
    ) -> str:
        """Returns ``text`` in the given style, reset at the end."""
        if not self.enabled or not text:
            return text

        prefix = ''
        if bold:
            prefix += '\033[1m'
        if dim:
            prefix += '\033[2m'
        if fg is not None:
            prefix += self._mapper.fg(*fg)
        if bg is not None:
            prefix += self._mapper.bg(*bg)
        return f'{prefix}{text}{RESET}' if prefix else text

    def with_background(self, text: str, bg: RGB, *, fill: bool = False) -> str:
        """Returns ``text`` on a background color.

        Styles inside ``text`` end with a reset, which would also reset the background, so
        the background is set again after each reset.

        :param text: A single line of text, possibly with escape sequences from this painter.
        :param bg: The background color.
        :param fill: Whether to extend the background to the end of the terminal row.
        """
        if not self.enabled or not (text or fill):
            return text

        start = self._mapper.bg(*bg)
        end = f'\033[K{RESET}' if fill else RESET
        return f'{start}{text.replace(RESET, RESET + start)}{end}'

    def fill_row(self, text: str, bg: RGB) -> str:
        """Returns ``text`` followed by the rest of its terminal row in a background color.

        Unlike :meth:`with_background`, ``text`` itself keeps its own style and has no background.

        :param text: A single line of text, possibly with escape sequences from this painter.
        :param bg: The background color.
        """
        if not self.enabled:
            return text
        return f'{text}{self._mapper.bg(*bg)}\033[K{RESET}'

    def gray(self, text: str) -> str:
        """Returns ``text`` in gray.

        With 8 colors there is no gray, and the nearest color would be white, so the text is
        dimmed instead.
        """
        if self._depth is ColorDepth.COLORS_8:
            return self.paint(text, dim=True)
        return self.paint(text, GRAY)


def sanitize(text: str) -> str:
    """Removes escape sequences and control characters, except new lines and tabs.

    Log messages contain data of other people (chat messages, usernames, etc.). Without
    this, such data could recolor the terminal, overwrite earlier lines or hide text.
    """
    return _CONTROL_RE.sub('', _ESCAPE_RE.sub('', text))


def visible_width(text: str) -> int:
    """An upper bound of the number of terminal cells ``text`` takes.

    Escape sequences take no space. Wide characters (CJK, emoji) take two cells. A character
    followed by the emoji variation selector counts as two as well, because terminals
    disagree on its width.
    """
    text = _SGR_RE.sub('', text)
    width = 0
    for index, char in enumerate(text):
        if unicodedata.combining(char) or char in '​‍︎️':
            continue
        if unicodedata.east_asian_width(char) in 'WF':
            width += 2
        elif text[index + 1 : index + 2] == '️':
            width += 2
        else:
            width += 1
    return width


def terminal_width(default: int = 100) -> int:
    """Width of the terminal in columns. ``default`` is used if it can't be determined."""
    return shutil.get_terminal_size((default, 24)).columns


def translate_message(message: object, translator: Translator | None) -> str:
    """Returns ``message`` as a string, translated if it is translatable."""
    if isinstance(message, TranslatableMixin):
        return message.translate_(translator=translator)
    return str(message)


def _value_color(value: object) -> RGB | None:
    if isinstance(value, bool):
        return GREEN if value else RED
    if isinstance(value, str):
        return GREEN
    if isinstance(value, (int, float)):
        return CYAN
    return None


def _is_plain_container(value: object) -> bool:
    """Whether ``value`` is a list, tuple or dict that does not change its ``repr``."""
    return type(value).__repr__ in _PLAIN_REPRS


def render_value(
    value: object,
    painter: Painter,
    depth: int = 0,
    seen: frozenset[int] = frozenset(),
) -> str:
    """Returns ``repr(value)`` with colored values.

    Strings are green, numbers are cyan, ``True`` is green and ``False`` is red. Brackets
    of lists, tuples and dicts cycle through yellow, cyan and red by nesting depth. Other
    values are not colored.
    """
    if not _is_plain_container(value):
        return painter.paint(sanitize(repr(value)), _value_color(value))

    color = _CONTAINER_COLORS[depth % len(_CONTAINER_COLORS)]
    if isinstance(value, dict):
        opening, closing = '{', '}'
    elif isinstance(value, tuple):
        opening, closing = '(', ')'
    else:
        opening, closing = '[', ']'

    if id(value) in seen:
        return painter.paint(f'{opening}...{closing}', color)
    seen = seen | {id(value)}

    if isinstance(value, dict):
        items = [
            f'{render_value(key, painter, depth + 1, seen)}: '
            f'{render_value(item, painter, depth + 1, seen)}'
            for key, item in value.items()
        ]
    else:
        assert isinstance(value, (list, tuple))
        items = [render_value(item, painter, depth + 1, seen) for item in value]

    body = ', '.join(items)
    if isinstance(value, tuple) and len(items) == 1:
        body += ','
    return painter.paint(opening, color) + body + painter.paint(closing, color)


def format_message(
    template: str,
    args: tuple[object, ...] | Mapping[str, object] | None,
    painter: Painter,
) -> str:
    """Applies ``%`` formatting to ``template`` like :mod:`logging` does, and colors the values.

    Errors in the template or in the arguments are raised exactly as ``template % args``
    would raise them. Escape sequences and control characters are removed from the result.
    The text without colors is always the same as the text of the plain ``%`` formatting.
    """
    if not args:
        return sanitize(template)

    plain = sanitize(template % args)
    if not painter.enabled:
        return plain

    try:
        colored = _color_percent(template, args, painter)
    except Exception:  # A coloring bug must not cost the message.
        return plain

    if _SGR_RE.sub('', colored) != plain:
        return plain
    return colored


def _color_percent(
    template: str,
    args: tuple[object, ...] | Mapping[str, object],
    painter: Painter,
) -> str:
    mapping = args if isinstance(args, Mapping) else None
    positional: tuple[object, ...] = () if isinstance(args, Mapping) else args
    position = 0
    cursor = 0
    output: list[str] = []

    for match in _PERCENT_RE.finditer(template):
        output.append(sanitize(template[cursor : match.start()]))
        cursor = match.end()

        conversion = match['conversion']
        if conversion == '%':
            output.append('%')
            continue

        stars: list[object] = []
        for part in (match['width'], match['precision']):
            if part in ('*', '.*'):
                if mapping is not None:
                    raise TypeError('* cannot be used with a mapping')
                stars.append(positional[position])
                position += 1

        if match['key'] is not None:
            if mapping is None:
                raise TypeError('format requires a mapping')
            value = mapping[match['key']]
        elif mapping is not None:
            value = mapping
        else:
            value = positional[position]
            position += 1

        spec = '%' + ''.join(
            match[group] or '' for group in ('flags', 'width', 'precision', 'length', 'conversion')
        )
        formatted = spec % (*stars, value)

        if (
            conversion in 'sr'
            and not match['width']
            and not match['precision']
            and _is_plain_container(value)
        ):
            output.append(render_value(value, painter))
        else:
            output.append(painter.paint(sanitize(formatted), _value_color(value)))

    output.append(sanitize(template[cursor:]))
    return ''.join(output)


def _display_path(filename: str) -> tuple[str, bool]:
    """Path to show for a frame and whether the frame belongs to a library."""
    if filename.startswith('<'):
        return filename, True

    path = Path(filename)
    parts = path.parts
    if 'site-packages' in parts:
        index = len(parts) - 1 - parts[::-1].index('site-packages')
        return '/'.join(parts[index:]), True

    try:
        return 'stdlib/' + path.resolve().relative_to(_STDLIB).as_posix(), True
    except ValueError, OSError:
        pass

    try:
        return path.resolve().relative_to(Path.cwd()).as_posix(), False
    except ValueError, OSError:
        return str(path), False


def _frame_lines(frame: traceback.FrameSummary, painter: Painter) -> list[str]:
    shown, library = _display_path(frame.filename)
    shown, name = sanitize(shown), sanitize(frame.name)

    if library:
        lines = [painter.paint(f'{shown}:{frame.lineno} in {name}', dim=True)]
    else:
        lines = [
            painter.paint(shown, bold=True)
            + ':'
            + painter.paint(str(frame.lineno), YELLOW)
            + f' in {name}'
        ]

    raw = sanitize(linecache.getline(frame.filename, frame.lineno or 0)).rstrip('\n')
    code = raw.lstrip()
    if not code:
        return lines
    lines.append('  ' + painter.paint(code, dim=library))

    one_line = frame.end_lineno in (None, frame.lineno)
    if not library and one_line and frame.colno is not None and frame.end_colno is not None:
        indent = len(raw) - len(code)
        encoded = raw.encode()
        start = len(encoded[: frame.colno].decode(errors='ignore')) - indent
        end = len(encoded[: frame.end_colno].decode(errors='ignore')) - indent
        if 0 <= start < end <= len(code) and not (start == 0 and end == len(code)):
            lines.append('  ' + ' ' * start + painter.paint('^' * (end - start), RED))
    return lines


def _collapse(frames: Sequence[traceback.FrameSummary]) -> list[traceback.FrameSummary | int]:
    """Frames of a stack. A long run of the same frame (recursion) is cut to a few frames
    followed by the number of omitted ones."""
    result: list[traceback.FrameSummary | int] = []
    for _, group in groupby(frames, key=lambda i: (i.filename, i.lineno, i.name)):
        run = list(group)
        result.extend(run[:_REPEATED_FRAMES_SHOWN])
        if len(run) > _REPEATED_FRAMES_SHOWN:
            result.append(len(run) - _REPEATED_FRAMES_SHOWN)
    return result


def _message_lines(exception: traceback.TracebackException, painter: Painter) -> list[str]:
    text = sanitize(''.join(exception.format_exception_only()).rstrip('\n'))
    first, _, rest = text.partition('\n')

    name = exception.exc_type_str
    if first.startswith(name):
        first = painter.paint(name, RED, bold=True) + first[len(name) :]
    return [first, *rest.split('\n')] if rest else [first]


def _exception_lines(exception: traceback.TracebackException, painter: Painter) -> list[str]:
    lines: list[str] = []

    if exception.__cause__ is not None:
        lines += _exception_lines(exception.__cause__, painter)
        lines += ['', painter.paint(
            'The above exception was the direct cause of the following one:', dim=True
        ), '']  # fmt: skip
    elif exception.__context__ is not None and not exception.__suppress_context__:
        lines += _exception_lines(exception.__context__, painter)
        lines += ['', painter.paint(
            'During handling of the above exception, another exception occurred:', dim=True
        ), '']  # fmt: skip

    for item in _collapse(exception.stack):
        if isinstance(item, int):
            lines.append(painter.paint(f'[Previous frame repeated {item} more times]', dim=True))
        else:
            lines += _frame_lines(item, painter)

    lines += _message_lines(exception, painter)

    group = exception.exceptions or ()
    for number, sub_exception in enumerate(group, 1):
        lines += ['', painter.paint(f'── Sub-exception {number} of {len(group)} ──', dim=True)]
        lines += ['  ' + line for line in _exception_lines(sub_exception, painter)]
    return lines


def render_exception(exception: BaseException, painter: Painter, width: int) -> str:
    """Returns a traceback in a red frame.

    If the frame fits into ``width``, it is a full rectangle: the text area is as wide as the
    longest line plus one space, and every line is padded to it. A rectangle that is as wide
    as the terminal, or wider, would wrap, so it must be strictly narrower than ``width``.

    Otherwise the frame has a bar on the left and rules on top and bottom, and no right
    border, because lines that are longer than the terminal would break it. Its rules are one
    column narrower than the terminal, but not wider than 120 columns, and not narrower than
    the title needs.

    Frames of libraries are dimmed, the failing expression of a frame of the project is
    underlined with ``^``. Chained exceptions and exception groups are included.

    :param exception: The exception to render.
    :param painter: Painter to color the frame. Without colors, the frame is plain text.
    :param width: Width of the terminal in columns.
    """
    title = sanitize(type(exception).__name__)
    title_width = visible_width(title)
    body = [
        line.replace('\t', '    ')
        for line in _exception_lines(
            traceback.TracebackException.from_exception(exception), painter
        )
    ]
    bar = painter.paint('│', RED)
    heading = painter.paint('╭─ ', RED) + painter.paint(title, RED, bold=True)

    text_width = max(map(visible_width, body), default=0) + 1
    box_width = max(text_width + 3, title_width + 8)
    if box_width < width:
        top = heading + painter.paint(' ' + '─' * (box_width - title_width - 5) + '╮', RED)
        bottom = painter.paint('╰' + '─' * (box_width - 2) + '╯', RED)
        rows = (f'{bar} {line}{" " * (box_width - 3 - visible_width(line))}{bar}' for line in body)
        return '\n'.join([top, *rows, bottom])

    rule_width = max(min(width - 1, 120), title_width + 8)
    top = heading + painter.paint(' ' + '─' * (rule_width - title_width - 4), RED)
    bottom = painter.paint('╰' + '─' * (rule_width - 1), RED)
    return '\n'.join([top, *((f'{bar} {line}' if line else bar) for line in body), bottom])
