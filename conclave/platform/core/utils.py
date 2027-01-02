from __future__ import annotations

__all__ = ['retry_on_lock', 'replace_with_retry']

from pathlib import Path
import time
import os
from collections.abc import Callable

def retry_on_lock[T](operation: Callable[[], T], attempts: int = 10, delay: float = 0.5) -> T:
    """Runs the operation and repeats it while it raises :class:`PermissionError`.

    This function can block the event loop, so async code should call it through
    :func:`asyncio.to_thread`.

    :param operation: Operation to run.
    :param attempts: Maximum number of attempts.
    :param delay: Delay between attempts in seconds.
    :return: Result of the operation.

    :raises PermissionError: If the last attempt failed.
    """
    # Windows defender / OneDrive / other staff can hold a handle to path for some time.
    for _ in range(attempts - 1):
        try:
            return operation()
        except PermissionError:
            time.sleep(delay)
    return operation()


def replace_with_retry(src: Path, dst: Path, attempts: int = 10, delay: float = 0.5) -> None:
    """Moves a file or a directory and repeats it while it raises :class:`PermissionError`.

    An existing destination file is replaced.

    This function can block the event loop, so async code should call it through
    :func:`asyncio.to_thread`.

    :param src: Current path.
    :param dst: New path.
    :param attempts: Maximum number of attempts.
    :param delay: Delay between attempts in seconds.

    :raises PermissionError: If the last attempt failed.
    """
    retry_on_lock(lambda: os.replace(src, dst), attempts, delay)
