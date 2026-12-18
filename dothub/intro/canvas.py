from __future__ import annotations

import re
from typing import TextIO, Literal
from dataclasses import dataclass
from collections.abc import Sequence

from hubplatform.logging.colors import RGB, ColorDepth, ColorMapper

from .widgets import Widget, RenderedWidget


RESET = '\033[0m'
ESCAPE_SEQUENCE = re.compile(r'\033\[[0-9;?]*[A-Za-z]')


@dataclass(frozen=True)
class Frame:
    rows: tuple[str, ...]
    """Rows of the picture. They can contain color escape sequences."""

    @property
    def height(self) -> int:
        return len(self.rows)

    @property
    def width(self) -> int:
        """Width of the widest row in terminal columns (escape sequences take no place)."""
        return max(len(ESCAPE_SEQUENCE.sub('', row)) for row in self.rows)


class Screen:
    def __init__(self, io: TextIO, colors: ColorMapper | None = None) -> None:
        """
        :param colors: Maps the colors of the widgets to what the terminal can show.
            By default, detected from ``io``: no colors if it is not a color terminal.
        """
        self._io = io
        self._colors = colors if colors is not None else ColorMapper(ColorDepth.detect(io))
        self._widgets: list[Widget] = []
        self._height = 0  # rows the previous frame took

    def _write(self, data: str) -> None:
        self._io.write(data)
        self._io.flush()

    def draw(self) -> None:
        rows = self.render().rows
        out = ''
        if self._height:
            out += f'\033[{self._height}A'  # up to the first row of the previous frame
        out += ''.join(f'\r\033[2K{row}\n' for row in rows)  # rewrite each row in place
        out += '\r\033[J'  # erase what is left of a taller previous frame
        self._write(out)
        self._height = len(rows)

    def render(self) -> Frame:
        if not self._widgets:
            return Frame(rows=('',))

        current_index = 0
        result = []
        while True:
            if current_index >= len(self._widgets):
                return Frame(rows=tuple(result))

            current_line = []
            for i in self._widgets[current_index:]:
                current_line.append(i)
                current_index += 1
                if i.LINEBREAKER:
                    break

            result.extend(self._merge_widgets(current_line))

    def _merge_widgets(
        self,
        widgets: Sequence[Widget],
        align_vertical: Literal['up', 'down', 'center'] = 'down',
    ) -> list[str]:
        rendered_widgets: list[RenderedWidget] = []
        for i in widgets:
            rendered = i.draw()
            if not rendered:
                continue
            rendered_widgets.append(rendered)

        max_height = max(i.height for i in rendered_widgets)
        for index, widget in enumerate(rendered_widgets):
            if widget.height == max_height:
                continue

            lines_to_add = max_height - widget.height
            empty_line = ' ' * widget.width
            if align_vertical == 'up':
                new = f'{widget.value}\n{"\n".join(empty_line for _ in range(lines_to_add))}'
            elif align_vertical == 'down':
                new = f'{"\n".join(empty_line for _ in range(lines_to_add))}\n{widget.value}'
            else:
                upper_lines = lines_to_add // 2 + bool(lines_to_add % 2)
                lower_lines = lines_to_add // 2
                new = f'{"\n".join(empty_line for _ in range(upper_lines))}\n{widget.value}'
                if lower_lines:
                    new += f'\n{"\n".join(empty_line for _ in range(lower_lines))}'
            rendered_widgets[index] = RenderedWidget(new, widget.color)

        # The size of the widgets is measured by the text without colors. Colors are added
        # only now, when the rows are joined.
        split = [(i.value.splitlines(), i.color) for i in rendered_widgets]
        lines: list[str] = []
        for line_index in range(max_height):
            lines.append(''.join(self._paint(rows[line_index], color) for rows, color in split))

        return lines

    def _paint(self, text: str, color: RGB | None) -> str:
        """Wraps the text in the color escape sequences, if the terminal can show the color."""
        if color is None or not text.strip():
            return text

        start = self._colors.fg(*color)
        if not start:  # the terminal shows no colors
            return text
        return f'{start}{text}{RESET}'

    def add_widget(self, widget: Widget) -> None:
        self._widgets.append(widget)

    @property
    def widgets(self) -> tuple[Widget, ...]:
        return tuple(self._widgets)

    def replace_widget(self, index: int, widget: Widget) -> None:
        self._widgets[index] = widget

    def remove_widget(self, widget: Widget | int) -> None:
        try:
            if isinstance(widget, Widget):
                self._widgets.remove(widget)
            else:
                self._widgets.pop(widget)
        except ValueError, IndexError:
            pass

    def hide_cursor(self) -> None:
        self._write('\033[?25l')

    def show_cursor(self) -> None:
        self._write('\033[?25h')
