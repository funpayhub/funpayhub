from __future__ import annotations


__all__ = [
    'confirmable_button',
    'text_navigation_buttons',
    'cancel_button',
]

from random import shuffle

from conclave.platform.i18n import i
from conclave.platform.telegram.ui import Button, MenuContext
from conclave.platform.telegram.callback_data import CallbackData

from .callbacks import (
    DummyCallback,
    ClearStateCallback,
    ChangePageToCallback,
    ToggleConfirmationCallback,
)


def confirmable_button(
    id: str,
    ctx: MenuContext,
    text: str,
    callback_data: CallbackData = DummyCallback(),
    style: str | None = None,
    cancel_buttons: int = 1,
    randomize_confirm_button_pos: bool = False,
    cancel_callback_data: CallbackData | None = None,
    cancel_button_style: str | None = None,
    cancel_button_text: str = 'Отмена',
) -> list[Button]:
    key = f'app-telegram_component-ui-open_confirmation-{id}'
    confirmation_opened = ctx.data.get(key)
    if cancel_buttons < 1 or cancel_buttons > 10:
        raise ValueError('`cancel_buttons` must be between 1 and 10 inclusive.')

    btn = Button(
        text=text,
        button_id=f'app-telegram_component-ui-toggle_confirmation-{id}',
        callback_data=ToggleConfirmationCallback(confirmation_id=id),
        style=style,
    )

    if not confirmation_opened:
        return [btn]

    cancel = Button(
        text=cancel_button_text,
        button_id=f'app-telegram_component-ui-toggle_confirmation-{id}',
        callback_data=ToggleConfirmationCallback(confirmation_id=id)
        if cancel_callback_data is None
        else cancel_callback_data,
        style=cancel_button_style,
    )

    result = [
        Button(button_id=id, text=text, callback_data=callback_data, style=style),
        *[cancel.model_copy() for _ in range(cancel_buttons)],
    ]
    if randomize_confirm_button_pos:
        shuffle(result)
    return result


def _nav_button(button_id: str, text_id: str, text: str, enabled: bool, page: int) -> Button:
    return Button(
        button_id=button_id,
        text=text,
        callback_data=ChangePageToCallback(text_page={text_id: page})
        if enabled
        else DummyCallback(),
        disabled=not enabled,
    )


def text_navigation_buttons(id: str, max_pages: int, current_page: int) -> list[Button]:
    if max_pages < 2:
        return []

    return [
        _nav_button(
            'app-telegram_component-ui-text_navigation-first',
            id,
            '⇤',
            current_page > 0,
            0,
        ),
        _nav_button(
            'app-telegram_component-ui-text_navigation-prev',
            id,
            '←',
            current_page > 0,
            current_page - 1,
        ),
        Button(
            button_id='app-telegram_component-ui-text_navigation-counter',
            text=f'{current_page + 1} / {max_pages}',
            callback_data=DummyCallback(),
            disabled=True,
        ),
        _nav_button(
            'app-telegram_component-ui-text_navigation-next',
            id,
            '→',
            current_page < max_pages - 1,
            current_page + 1,
        ),
        _nav_button(
            'app-telegram_component-ui-text_navigation-last',
            id,
            '⇥',
            current_page < max_pages - 1,
            max_pages - 1,
        ),
    ]


def cancel_button(open_session_id: str | None = None) -> Button:
    return Button(
        button_id='app-telegram_component-ui-cancel',
        text=i('app-telegram_component-ui-basic-widgets-cancel', 'Отмена'),
        callback_data=ClearStateCallback(open_session_id=open_session_id),
        style='danger',
    )
