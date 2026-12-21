from __future__ import annotations


__all__ = ['Intro']

import os
import sys
from collections.abc import Sequence

from hubplatform.logging.colors import RGB

from .canvas import Screen
from .animation import Erase, Sleep, Animation, RevealText, TypeGlyphs


HEADER_COLOR = (141, 214, 255)
VALUE_COLOR = (15, 191, 62)
BORDER_COLOR: RGB | None = None


def _table(rows: Sequence[tuple[str, str]]) -> tuple[str, tuple[RGB | None, ...]]:
    """One-column table: each header in its own cell above its value.

    :return: Text of the table and the color of each of its characters.
    """
    width = max(len(cell) for row in rows for cell in row)
    line = '─' * (width + 2)
    text = ''
    colors: list[RGB | None] = []

    def add(part: str, color: RGB | None) -> None:
        nonlocal text
        text += part
        colors.extend([color] * len(part))

    add(f'\n┌{line}┐', BORDER_COLOR)
    for index, (header, value) in enumerate(rows):
        for cell_index, (cell, color) in enumerate(((header, HEADER_COLOR), (value, VALUE_COLOR))):
            if index or cell_index:
                add(f'\n├{line}┤', BORDER_COLOR)
            add('\n│ ', BORDER_COLOR)
            add(cell.ljust(width), color)
            add(' │', BORDER_COLOR)
    add(f'\n└{line}┘', BORDER_COLOR)
    return text, tuple(colors)


class Intro:
    def __init__(self, version: str) -> None:
        table_text, table_colors = _table(
            [
                ('Version', version),
                ('GitHub', 'https://github.com/funpayhub/funpayhub'),
                ('Telegram', 'https://t.me/funpayhub'),
            ],
        )
        self._animation = Animation(
            steps=(
                TypeGlyphs(text='FunPayHub', delay=(0.07, 0.15)),
                Sleep(delay=0.2),
                Erase(widgets_amount=9, delay=0.05),
                Sleep(delay=0.2),
                TypeGlyphs(text='GGSelHub', delay=(0.07, 0.15)),
                Sleep(delay=0.2),
                Erase(widgets_amount=8, delay=0.05),
                TypeGlyphs(text='Playero', delay=(0.07, 0.15)),
                Erase(widgets_amount=7, delay=0.05),
                Sleep(delay=0.5),
                TypeGlyphs(text='.', delay=0, color=(248, 35, 41)),
                Sleep(delay=(0.2, 0.3)),
                TypeGlyphs(text='h', delay=0, color=(255, 206, 18)),
                Sleep(delay=0.2),
                TypeGlyphs(text='u', delay=0, color=(3, 206, 99)),
                Sleep(delay=0.2),
                TypeGlyphs(text='b', delay=0, color=(0, 190, 235)),
                Sleep(delay=0.4),
                RevealText(text=table_text, colors=table_colors, frames=50),
                Sleep(delay=0.5),
            ),
        )

    def play(self) -> None:
        if os.environ.get('NO_INTRO'):
            return
        if not sys.stdout.isatty():
            return

        screen = Screen(sys.stdout)

        try:
            screen.hide_cursor()
            self._animation.execute(screen)
        finally:
            screen.show_cursor()
