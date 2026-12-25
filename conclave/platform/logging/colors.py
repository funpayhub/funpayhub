from __future__ import annotations


__all__ = ['RGB', 'ColorDepth', 'ColorMapper']

import os
import sys
from typing import TextIO
from enum import IntEnum
from functools import lru_cache
from collections.abc import Mapping, Sequence


type RGB = tuple[int, int, int]


class ColorDepth(IntEnum):
    """How many colors a terminal can show. Ordered: ``depth >= ColorDepth.COLORS_256``."""

    NONE = 0
    COLORS_8 = 1
    COLORS_16 = 2
    COLORS_256 = 3
    TRUECOLOR = 4

    @classmethod
    def detect(
        cls,
        stream: TextIO = sys.stderr,
        env: Mapping[str, str] = os.environ,
    ) -> ColorDepth:
        """Best guess of the color depth of the terminal ``stream`` is connected to."""
        if env.get('NO_COLOR'):
            return cls.NONE
        forced = bool(env.get('FORCE_COLOR') or env.get('CLICOLOR_FORCE'))
        if not forced and not stream.isatty():
            return cls.NONE

        term = env.get('TERM', '')
        if term == 'dumb':
            return cls.NONE
        if env.get('COLORTERM', '').lower() in ('truecolor', '24bit') or 'WT_SESSION' in env:
            return cls.TRUECOLOR
        if '256color' in term:
            return cls.COLORS_256
        if term == 'linux' or term.startswith(('xterm', 'screen', 'tmux', 'rxvt', 'ansi')):
            return cls.COLORS_16
        return cls.COLORS_8


# Reference values of the 16 ANSI colors (xterm defaults). Real shades depend on the theme.
_ANSI_16: tuple[RGB, ...] = (
    (0, 0, 0), (205, 0, 0), (0, 205, 0), (205, 205, 0),
    (0, 0, 238), (205, 0, 205), (0, 205, 205), (229, 229, 229),
    (127, 127, 127), (255, 0, 0), (0, 255, 0), (255, 255, 0),
    (92, 92, 255), (255, 0, 255), (0, 255, 255), (255, 255, 255),
)  # fmt: skip
_ANSI_8: tuple[RGB, ...] = _ANSI_16[:8]
_CUBE_LEVELS = (0, 95, 135, 175, 215, 255)


def distance(a: RGB, b: RGB) -> float:
    r"""Calculates the "redmean" distance between two RGB colors, **without the square root**.

    An approximation of perceived color difference, closer to human vision than the plain
    Euclidean distance in RGB space. Based on
    `Colour metric <https://www.compuphase.com/cmetric.htm>`_.

    The original formula, where :math:`C_1` and :math:`C_2` are the two colors:

    .. math::

       \bar{r} = \frac{C_{1,R} + C_{2,R}}{2}

       \Delta R = C_{1,R} - C_{2,R}, \quad
       \Delta G = C_{1,G} - C_{2,G}, \quad
       \Delta B = C_{1,B} - C_{2,B}

       \Delta C = \sqrt{
           \left(2 + \frac{\bar{r}}{256}\right) \Delta R^2
           + 4 \Delta G^2
           + \left(2 + \frac{255 - \bar{r}}{256}\right) \Delta B^2
       }

    This function returns :math:`\Delta C^2`: the expression under the square root.
    The root is left out, because the result is only used to compare distances
    (which color is closer), never to report them, and the square root does not change
    the result of a comparison: if ``a < b``, then ``sqrt(a) < sqrt(b)``.
    Skipping it saves one calculation per comparison.

    The returned value is therefore not comparable to distances from other sources.
    To compare it with a threshold, square the threshold. Take :func:`math.sqrt` of
    the result to get :math:`\Delta C`.

    :param a: First color.
    :param b: Second color.
    :return: Squared distance :math:`\Delta C^2` between ``a`` and ``b``.
        ``0`` for identical colors.
    """

    mean_r = (a[0] + b[0]) / 2
    diff_r, diff_g, diff_b = a[0] - b[0], a[1] - b[1], a[2] - b[2]
    return (
        (2 + mean_r / 256) * diff_r * diff_r
        + 4 * diff_g * diff_g
        + (2 + (255 - mean_r) / 256) * diff_b * diff_b
    )


def nearest(rgb: RGB, palette: Sequence[RGB]) -> int:
    """Returns the index of the color in ``palette`` that is nearest to ``rgb``.

    Distances are measured with :func:`distance`. If several colors are equally near,
    the first one wins.

    :param rgb: The color to look for.
    :param palette: Colors to choose from. Must not be empty.
    :return: Index of the nearest color in ``palette``.
    :raises ValueError: If ``palette`` is empty.
    """
    return min(range(len(palette)), key=lambda i: distance(rgb, palette[i]))


@lru_cache(maxsize=512)
def _nearest_256(rgb: RGB) -> int:
    """Index of the closest color in the 6x6x6 cube (16-231) or the gray ramp (232-255).
    Indexes 0-15 are skipped: they depend on the theme."""
    levels = [min(range(6), key=lambda i: abs(_CUBE_LEVELS[i] - v)) for v in rgb]
    cube_rgb: RGB = (_CUBE_LEVELS[levels[0]], _CUBE_LEVELS[levels[1]], _CUBE_LEVELS[levels[2]])
    cube_index = 16 + 36 * levels[0] + 6 * levels[1] + levels[2]

    gray_step = min(range(24), key=lambda i: abs(8 + 10 * i - sum(rgb) / 3))
    gray = 8 + 10 * gray_step

    if distance(rgb, cube_rgb) <= distance(rgb, (gray, gray, gray)):
        return cube_index
    return 232 + gray_step


class ColorMapper:
    """Turns an RGB color into the closest escape sequence the terminal can show."""

    def __init__(self, depth: ColorDepth) -> None:
        self._depth = depth

    @property
    def depth(self) -> ColorDepth:
        return self._depth

    def fg(self, *rgb: int) -> str:
        return self._sequence(rgb, background=False)  # type: ignore

    def bg(self, *rgb: int) -> str:
        return self._sequence(rgb, background=True)  # type: ignore

    def _sequence(self, rgb: RGB, *, background: bool) -> str:
        if len(rgb) != 3 or not all(isinstance(i, int) and 0 <= i <= 255 for i in rgb):
            raise ValueError(f'RGB must be three integers from 0 to 255, not {rgb!r}.')

        match self._depth:
            case ColorDepth.NONE:
                return ''
            case ColorDepth.TRUECOLOR:
                return f'\033[{48 if background else 38};2;{rgb[0]};{rgb[1]};{rgb[2]}m'
            case ColorDepth.COLORS_256:
                return f'\033[{48 if background else 38};5;{_nearest_256(rgb)}m'
            case ColorDepth.COLORS_16:
                index = nearest(rgb, _ANSI_16)
            case ColorDepth.COLORS_8:
                index = nearest(rgb, _ANSI_16[:8])

        base = (40 if background else 30) if index < 8 else (100 if background else 90)
        return f'\033[{base + index % 8}m'
