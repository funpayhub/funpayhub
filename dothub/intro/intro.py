from __future__ import annotations


__all__ = ['Intro']

import os
import sys

from .canvas import Screen
from .animation import Erase, Sleep, TypeText, Animation, RevealText, TypeGlyphs


class Intro:
    def __init__(self) -> None:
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
                TypeText(text='\nGitHub: ', delay=0.03, color=(141, 214, 255)),
                RevealText(text='https://github.com/funpayhub/funpayhub', color=(15, 191, 62)),
                TypeText(text='\nTelegram: ', delay=0.03, color=(141, 214, 255)),
                RevealText(text='https://t.me/funpayhub', color=(15, 191, 62)),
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
