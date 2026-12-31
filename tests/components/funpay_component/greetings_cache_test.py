from __future__ import annotations

from types import SimpleNamespace
from pathlib import Path
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio

from conclave.app.components.funpay_component import greetings_cache
from conclave.app.components.funpay_component.greetings_cache import GreetingsCache


pytestmark = pytest.mark.asyncio

NOW = 1_000_000
DAY = 3600 * 24

C1, C2, C3, C4, C8, C9, UNKNOWN = (f'users-1-{i}' for i in (1, 2, 3, 4, 8, 9, 404))


@pytest.fixture(autouse=True)
def clock(monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Clock of the cache. Set ``clock.now`` to change the current time."""
    clock = SimpleNamespace(now=NOW)
    monkeypatch.setattr(greetings_cache, 'time', SimpleNamespace(time=lambda: clock.now))
    return clock


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / 'cache.db'


@pytest_asyncio.fixture
async def cache(path: Path) -> AsyncIterator[GreetingsCache]:
    cache = await GreetingsCache.from_db(path)
    yield cache
    await cache.close()


# ------- Marking and getting -------
async def test_marked_chat_stores_current_time(
    cache: GreetingsCache,
    clock: SimpleNamespace,
) -> None:
    clock.now = NOW + 0.9
    await cache.update(C1, C2)

    assert await cache.get(C1) == NOW
    assert await cache.get(C2) == NOW


async def test_unknown_chat_has_no_time(cache: GreetingsCache) -> None:
    await cache.update(C1)

    assert await cache.get(C2) == -1


@pytest.mark.parametrize('ts', [0, NOW - 5, NOW + 5], ids=['zero', 'older', 'newer'])
async def test_time_is_overwritten(cache: GreetingsCache, ts: int) -> None:
    await cache.update(C1, C2)
    await cache.update(C1, ts=ts)

    assert await cache.get(C1) == ts
    assert await cache.get(C2) == NOW


async def test_all_chats_are_returned_most_recent_first(cache: GreetingsCache) -> None:
    assert await cache.get_all() == {}

    await cache.update(C1, ts=NOW - 10 * DAY)  # expired chats are returned too
    await cache.update(C2, ts=NOW)
    await cache.update(C3, ts=NOW - 10)

    assert list((await cache.get_all()).items()) == [
        (C2, NOW),
        (C3, NOW - 10),
        (C1, NOW - 10 * DAY),
    ]


async def test_removed_chat_is_new_again(cache: GreetingsCache) -> None:
    await cache.update(C1, C2, C3)
    await cache.remove(C1, C3, UNKNOWN)

    assert await cache.get_all() == {C2: NOW}
    assert await cache.is_new(C1)


async def test_nothing_changes_without_chat_names(cache: GreetingsCache) -> None:
    await cache.update(C1)
    await cache.update(ts=5)
    await cache.remove()

    assert await cache.get_all() == {C1: NOW}


# ------- New chats -------
async def test_chat_is_new_until_marked(cache: GreetingsCache) -> None:
    assert await cache.is_new(C1)

    await cache.update(C1)
    assert not await cache.is_new(C1)
    assert await cache.is_new(C2)


@pytest.mark.parametrize(
    ('age', 'is_new'),
    [(DAY - 1, False), (DAY, False), (DAY + 1, True)],
    ids=['before', 'exactly', 'after'],
)
async def test_chat_expires_in_a_day_by_default(
    cache: GreetingsCache,
    clock: SimpleNamespace,
    age: int,
    is_new: bool,
) -> None:
    await cache.update(C1)
    clock.now += age

    assert await cache.is_new(C1) is is_new
    assert await cache.get_new(C1) == ((C1,) if is_new else ())
    assert await cache.get_new() == ((C1,) if is_new else ())


async def test_max_age_is_used(cache: GreetingsCache) -> None:
    await cache.update(C1, ts=NOW - 10)

    assert await cache.is_new(C1, max_age=9)
    assert await cache.get_new(C1, max_age=9) == (C1,)
    assert await cache.get_new(max_age=9) == (C1,)

    assert not await cache.is_new(C1, max_age=11)
    assert await cache.get_new(C1, max_age=11) == ()
    assert await cache.get_new(max_age=11) == ()


async def test_new_chats_keep_requested_order(cache: GreetingsCache) -> None:
    await cache.update(C1, C4)
    await cache.update(C2, C3, ts=NOW - 2 * DAY)

    assert await cache.get_new(C9, C3, C1, C2, C8, C4) == (C9, C3, C2, C8)


async def test_only_expired_chats_are_new_without_chat_names(cache: GreetingsCache) -> None:
    await cache.update(C1)
    await cache.update(C2, C3, ts=NOW - 2 * DAY)

    assert sorted(await cache.get_new()) == [C2, C3]


# ------- Opening and closing -------
async def test_database_is_not_opened_before_loading(tmp_path: Path) -> None:
    path = tmp_path / 'some' / 'dir' / 'cache.db'
    cache = GreetingsCache(str(path))
    assert cache.path == path
    assert not path.parent.exists()

    await cache.load()
    assert path.exists()
    await cache.close()


async def test_chats_are_saved(cache: GreetingsCache, path: Path) -> None:
    await cache.update(C1, C2)
    await cache.remove(C2)
    await cache.close()

    reopened = await GreetingsCache.from_db(path)
    assert await reopened.get_all() == {C1: NOW}
    await reopened.close()


async def test_closed_cache_can_be_loaded_again(cache: GreetingsCache) -> None:
    await cache.update(C1)
    await cache.close()
    await cache.close()  # closing twice is allowed

    await cache.load()
    await cache.load()  # loading twice is allowed
    assert await cache.get(C1) == NOW


@pytest.mark.parametrize('was_loaded', [False, True], ids=['not_loaded', 'closed'])
async def test_cache_must_be_loaded(path: Path, was_loaded: bool) -> None:
    cache = GreetingsCache(path)
    if was_loaded:
        await cache.load()
        await cache.close()

    for call in (
        cache.get(C1),
        cache.get_all(),
        cache.get_new(),
        cache.get_new(C1),
        cache.is_new(C1),
        cache.update(C1),
        cache.remove(C1),
    ):
        with pytest.raises(RuntimeError, match='not loaded'):
            await call
