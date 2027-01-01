from __future__ import annotations

from typing import Any

from yarl import URL
from pyconfigtree.exceptions import ValidationError

from conclave.platform.i18n import i


async def entries_validator(value: int, _: Any) -> None:
    if value <= 0 or value > 100:
        raise ValidationError(
            i(
                'app-telegram_component-properties-validators-entries_validator-valid_not_in_range_error',
                'Значение должно быть числом от 1 до 100.',
            ),
        )


async def proxy_validator(value: str, _: Any) -> None:
    if not value:
        return

    try:
        url = URL(value)
    except ValueError, TypeError:
        raise ValidationError(
            i(
                'app-telegram_component-properties-validators-proxy_validator-invalid_proxy_url_error',
                'Невалидный Proxy URL.',
            ),
        )

    if url.scheme not in ('http', 'https', 'socks5'):
        raise ValidationError(
            i(
                'app-telegram_component-properties-validators-proxy_validator-invalid_proxy_scheme_error',
                f'Неподдерживаемая схема {url.scheme}. '
                f'Поддерживаются только: http, https, socks5.',
                {'scheme': url.scheme},
            ),
        )


async def golden_key_validator(value: str, _: Any) -> None:
    if not value:
        return

    if len(value) != 32:
        raise ValidationError(
            i(
                'app-telegram_component-properties-validators-golden_key_validator-invalid_key_error',
                'Невалидный golden_Key.',
            ),
        )
