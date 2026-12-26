"""
Custom session for the FunPayBotEngine framework that counts requests and waits out 429 errors.

Wraps the base session and tracks the number of requests sent,
e.g. for rate limiting or monitoring.

After a ``429 Too Many Requests`` response, requests of the same method class are paused and
retried. The pause doubles while FunPay keeps answering with 429.
"""

from __future__ import annotations


__all__ = [
    'FPBESession',
]

import time
import random
import asyncio
from typing import Any, TypeVar
from dataclasses import dataclass
from collections import Counter

from funpaybotengine import Bot, AioHttpSession
from funpaybotengine.methods import FunPayMethod
from funpaybotengine.client.session import Response
from funpaybotengine.exceptions.session_exceptions import RateLimitExceededError

from conclave.loggers import funpay_component as logger
from conclave.platform.i18n import i


T = TypeVar('T', bound=Any)

WAKE_SPREAD = 1
"""Within how many seconds requests that waited for the same pause are sent."""


@dataclass
class _Pause:
    """Pause of requests of one method class after 429 responses."""

    streak: int = 0
    """How many pauses in a row there were."""

    started_at: float = 0
    """When the current pause started (``time.monotonic()``)."""

    until: float = 0
    """Requests are not sent until this time (``time.monotonic()``)."""


class FPBESession(AioHttpSession):
    def __init__(
        self,
        proxy: str | None = None,
        default_headers: dict[str, str] | None = None,
        *,
        max_retries: int = 3,
        min_delay: float = 5,
        max_delay: float = 30,
    ) -> None:
        """
        :param max_retries: How many times a request is retried after 429 responses.
        :param min_delay: The first pause after a 429 response (in seconds).
        :param max_delay: The longest pause after a 429 response (in seconds).
        """
        super().__init__(proxy, default_headers)
        self._first_request = 0
        self._counter = Counter()
        self._max_retries = max_retries
        self._min_delay = min_delay
        self._max_delay = max_delay
        self._pauses: dict[type[FunPayMethod[Any]], _Pause] = {}

    async def make_request(
        self,
        method: FunPayMethod[T],
        bot: Bot,
        timeout: float | None = None,
        skip_session_cookies: bool = False,
    ) -> Response[T]:
        k = type(method)
        retries = 0
        while True:
            while (pause := self._pauses.get(k)) and (wait := pause.until - time.monotonic()) > 0:
                await asyncio.sleep(wait + random.uniform(0, WAKE_SPREAD))

            request_time = time.time()
            if not self._first_request:
                self._first_request = request_time
            self._counter.update([method.url])

            sent_at = time.monotonic()
            try:
                result = await super().make_request(method, bot, timeout, skip_session_cookies)
            except RateLimitExceededError:
                pause = self._pauses.setdefault(k, _Pause())
                if sent_at >= pause.started_at:
                    now = time.monotonic()
                    delay = min(self._min_delay * 2 ** min(pause.streak, 16), self._max_delay)
                    pause.streak += 1
                    pause.started_at = now
                    pause.until = now + delay
                    if retries < self._max_retries:
                        logger.warning(
                            i(
                                'fp_component-logs-session-429_paused',
                                'FunPay answered %s with 429 (Too Many Requests). '
                                'Pausing these requests for %.1f seconds.',
                            ),
                            k.__name__,
                            delay,
                        )

                if retries >= self._max_retries:
                    logger.warning(
                        i(
                            'fp_component-logs-session-429_gave_up',
                            'FunPay answered %s with 429 (Too Many Requests) %d times in a row. '
                            'Giving up.',
                        ),
                        k.__name__,
                        retries + 1,
                    )
                    raise
                retries += 1
                continue

            pause = self._pauses.get(k)
            if pause is not None and sent_at >= pause.started_at:
                del self._pauses[k]
            return result

    @property
    def counter(self) -> Counter:
        return self._counter

    @property
    def first_request_timestamp(self) -> float:
        return self._first_request
