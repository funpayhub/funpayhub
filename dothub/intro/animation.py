from __future__ import annotations

import time
import random
import string
from dataclasses import replace, dataclass

from hubplatform.logging.colors import RGB

from .canvas import Screen
from .widgets import Char, Glyph, Widget, NewLine


SCRAMBLE = string.ascii_letters + string.digits + '!#$%&*+-/:;<=>?@[]^_~'
"""Characters the letters of ``RevealText`` flicker with."""


type Delay = float | tuple[float, float]


class Step:
    def execute(self, screen: Screen) -> None:
        pass


@dataclass(frozen=True)
class Animation:
    steps: tuple[Step, ...]

    def execute(self, screen: Screen) -> None:
        for step in self.steps:
            step.execute(screen)


@dataclass(frozen=True)
class TypeGlyphs(Step):
    text: str
    delay: Delay
    color: RGB | None = None

    def execute(self, screen: Screen) -> None:
        sleep = Sleep(self.delay)
        glyphs = [Glyph(i, self.color) for i in self.text]
        for i in glyphs:
            screen.add_widget(i)
            screen.draw()
            sleep.execute(screen)


@dataclass(frozen=True)
class Erase(Step):
    widgets_amount: int
    delay: Delay

    def execute(self, screen: Screen) -> None:
        sleep = Sleep(self.delay)
        for _ in range(self.widgets_amount):
            if not screen.widgets:
                return

            screen.remove_widget(len(screen.widgets) - 1)
            screen.draw()
            sleep.execute(screen)


@dataclass(frozen=True)
class TypeText(Step):
    text: str
    delay: Delay
    color: RGB | None = None

    def execute(self, screen: Screen) -> None:
        sleep = Sleep(self.delay)
        for char in self.text:
            screen.add_widget(NewLine() if char == '\n' else Char(char, self.color))
            screen.draw()
            sleep.execute(screen)


@dataclass(frozen=True)
class RevealText(Step):
    """The whole text appears at once as random characters,
    then the letters turn into the real ones, from left to right.
    """

    text: str
    frames: int = 20
    frame_delay: Delay = 0.03
    charset: str = SCRAMBLE
    color: RGB | None = None
    colors: tuple[RGB | None, ...] | None = None
    """Color of each character of ``text``. Overrides ``color`` when set."""

    def execute(self, screen: Screen) -> None:
        if self.colors is not None and len(self.colors) != len(self.text):
            raise ValueError('`colors` must have one color for each character of `text`.')
        sleep = Sleep(self.frame_delay)
        first_index = len(screen.widgets)  # where our text starts on the screen
        settle_frames = self._pick_settle_frames()

        # Put the whole text on the screen right away, so it has its final length.
        for _ in self.text:
            screen.add_widget(Char(' '))

        for frame in range(1, self.frames + 1):
            for position, char in enumerate(self.text):
                widget = self._widget_for(
                    char,
                    frame,
                    settle_frames[position],
                    self._color_at(position),
                )
                screen.replace_widget(first_index + position, widget)
            screen.draw()
            sleep.execute(screen)

    def _pick_settle_frames(self) -> list[int]:
        """For every letter: the frame from which it shows the real character."""
        result = []
        last_position = max(len(self.text) - 1, 1)
        for position in range(len(self.text)):
            place = position / last_position  # 0.0 for the first letter, 1.0 for the last
            turn = place * self.frames * 0.6  # letters on the left get their turn earlier
            flicker = random.uniform(2, self.frames * 0.4)  # how long it flickers after its turn
            result.append(min(self.frames, int(turn + flicker)))
        return result

    def _color_at(self, position: int) -> RGB | None:
        return self.colors[position] if self.colors is not None else self.color

    def _widget_for(
        self,
        char: str,
        frame: int,
        settle_frame: int,
        color: RGB | None,
    ) -> Widget:
        if char == '\n':
            return NewLine()
        if char == ' ' or frame >= settle_frame:
            return Char(char, color)
        return Char(random.choice(self.charset), color)


@dataclass(frozen=True)
class Sleep(Step):
    delay: float | tuple[float, float]

    def execute(self, screen: Screen) -> None:
        delay = self.delay if isinstance(self.delay, (int, float)) else random.uniform(*self.delay)
        time.sleep(delay)


@dataclass(frozen=True)
class ColorizeGlyphs(Step):
    widget_indexes: tuple[int, ...]
    colors: tuple[RGB, ...]
    delay: float | tuple[float, float]

    def execute(self, screen: Screen) -> None:
        if not self.widget_indexes:
            return

        sleep = Sleep(self.delay)
        for i in self.widget_indexes:
            widget = screen.widgets[i]
            screen.replace_widget(i, replace(widget, color=self.colors[0]))
        screen.draw()
        sleep.execute(screen)

        for index in self.widget_indexes[1:]:
            widget = screen.widgets[index]
            screen.replace_widget(index, replace(widget, color=self.colors[index]))
            screen.draw()
            sleep.execute(screen)
