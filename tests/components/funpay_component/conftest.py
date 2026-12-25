from __future__ import annotations

from pathlib import Path
from collections.abc import AsyncGenerator

import pytest_asyncio
from pytest import fixture

from conclave.app.components.funpay_component import FunPayProperties
from conclave.app.components.funpay_component.greetings_cache import GreetingsCache


@fixture()
def funpay_props() -> FunPayProperties:
    return FunPayProperties()


@pytest_asyncio.fixture
async def greetings_cache(tmp_path: Path) -> AsyncGenerator[GreetingsCache, None]:
    cache = await GreetingsCache.from_db(tmp_path / 'cache.db')
    yield cache
    await cache.close()
