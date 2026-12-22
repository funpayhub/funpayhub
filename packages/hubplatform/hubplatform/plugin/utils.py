from __future__ import annotations


__all__ = ['run_in_thread']

import asyncio
from collections.abc import Callable


async def run_in_thread[**P, T](func: Callable[P, T], *args: P.args, **kwargs: P.kwargs) -> T:
    """Run ``func`` in a thread.

    If the task is cancelled, this function waits until ``func`` stops using its files.

    :return: Result of ``func``.
    """
    task = asyncio.create_task(asyncio.to_thread(func, *args, **kwargs))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        await asyncio.wait([task])
        raise
