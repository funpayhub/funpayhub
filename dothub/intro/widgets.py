from __future__ import annotations

from typing import ClassVar
from dataclasses import field, dataclass
from itertools import batched

from hubplatform.logging.colors import RGB

from dothub.intro.glyphs import GLYPHS


class Widget:
    LINEBREAKER: ClassVar[bool] = False

    def draw(self) -> RenderedWidget:
        return RenderedWidget('')


@dataclass(frozen=True)
class RenderedWidget:
    value: str
    """Text of the widget without escape sequences: its size is measured by it."""
    color: RGB | None = None
    """Color of the text. ``None`` for the default color of the terminal."""

    _width: int = field(init=False)
    _height: int = field(init=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, '_width', max(len(i) for i in self.value.splitlines()))
        object.__setattr__(self, '_height', len(self.value.splitlines()))

    @property
    def width(self) -> int:
        return self._width

    @property
    def height(self) -> int:
        return self._height


class NewLine(Widget):
    LINEBREAKER = True

    def draw(self) -> RenderedWidget:
        return RenderedWidget('\n')


@dataclass(frozen=True)
class Char(Widget):
    char: str
    color: RGB | None = None

    def draw(self) -> RenderedWidget:
        return RenderedWidget(self.char, self.color)


@dataclass(frozen=True)
class Glyph(Widget):
    char: str
    color: RGB | None = None

    def draw(self) -> RenderedWidget:
        rows = GLYPHS[self.char]
        if not rows:
            return RenderedWidget('')

        if len(rows) % 2:
            rows += ((False,) * len(rows[0]),)

        lines = []
        for upper_line, lower_line in batched(rows, 2):
            line = ''
            for upper_char, lower_char in zip(upper_line, lower_line):
                if upper_char:
                    line += '█' if lower_char else '▀'
                else:
                    line += '▄' if lower_char else ' '
            line += ' '
            lines.append(line)
        return RenderedWidget('\n'.join(lines), self.color)
