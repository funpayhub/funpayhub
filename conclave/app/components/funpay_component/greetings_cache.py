from __future__ import annotations


__all__ = ['GreetingsCache']


import time
from typing import Self
from pathlib import Path

import aiosqlite


class GreetingsCache:
    """Remembers which chats are not new: ``chat name -> the time it was marked as not new``.

    A chat is new if it is not stored or if it was marked too long ago (see ``max_age`` of
    :meth:`is_new`). Expired chats are not removed automatically.

    Chats are stored in an SQLite database. Creating an instance does not open it: call
    :meth:`load` before using the cache (or create it with :meth:`from_db`) and :meth:`close`
    when it is no longer needed. Without a loaded database, methods that work with chats raise
    :exc:`RuntimeError`.

    :param path: Path to the database file.
    """

    def __init__(self, path: Path | str) -> None:
        self._path = Path(path)
        self._db: aiosqlite.Connection | None = None

    @property
    def path(self) -> Path:
        """Path to the database file."""
        return self._path

    async def get(self, chat_name: str) -> int:
        """Returns the time when the chat was marked as not new.

        :param chat_name: Chat name, such as ``users-1-2``.

        :return: Unix timestamp in seconds or ``-1`` if the chat is not stored.
        """
        async with self._conn.execute(
            'SELECT ts FROM greetings WHERE chat_name = ?',
            (chat_name,),
        ) as cursor:
            row = await cursor.fetchone()
        return row[0] if row else -1

    async def get_all(self) -> dict[str, int]:
        """Returns all stored chats, including expired ones.

        :return: ``{chat_name: timestamp}``, most recent first.
        """
        async with self._conn.execute(
            'SELECT chat_name, ts FROM greetings ORDER BY ts DESC',
        ) as cursor:
            return {row[0]: row[1] for row in await cursor.fetchall()}

    async def get_new(self, *chat_names: str, max_age: int = 3600 * 24) -> tuple[str, ...]:
        """Returns the chats that are new.

        :param chat_names: Names of the chats to check. If omitted, all stored chats are checked,
            so only expired ones are returned.
        :param max_age: How long a marked chat stays not new, in seconds. Defaults to 24 hours.

        :return: Names of the new chats, in the same order as in ``chat_names``. If ``chat_names``
            are omitted, the order is not defined.
        """
        threshold = time.time() - max_age

        if not chat_names:
            async with self._conn.execute(
                'SELECT chat_name FROM greetings WHERE ts < ?',
                (threshold,),
            ) as cursor:
                return tuple(row[0] for row in await cursor.fetchall())

        # Chats that are not stored count as timed out, so look up the fresh ones instead.
        placeholders = ', '.join('?' * len(chat_names))
        async with self._conn.execute(
            f'SELECT chat_name FROM greetings WHERE ts >= ? AND chat_name IN ({placeholders})',
            (threshold, *chat_names),
        ) as cursor:
            fresh = {row[0] for row in await cursor.fetchall()}
        return tuple(i for i in chat_names if i not in fresh)

    async def is_new(self, chat_name: str, max_age: int = 3600 * 24) -> bool:
        """Checks whether the chat is new: it is not stored or it has expired.

        :param chat_name: Chat name, such as ``users-1-2``.
        :param max_age: How long a marked chat stays not new, in seconds. Defaults to 24 hours.
        """
        return await self.get(chat_name) < time.time() - max_age

    async def update(self, *chat_names: str, ts: int | None = None) -> None:
        """Marks the chats as not new. Overwrites the time of the chats that are already stored.

        :param chat_names: Chat names.
        :param ts: Unix timestamp in seconds to store. Defaults to the current time.
        """
        ts = int(ts if ts is not None else time.time())
        await self._conn.executemany(
            'INSERT OR REPLACE INTO greetings (chat_name, ts) VALUES (?, ?)',
            [(i, ts) for i in chat_names],
        )
        await self._conn.commit()

    async def remove(self, *chat_names: str) -> None:
        """Removes the chats, so they become new again. Chats that are not stored are skipped.

        :param chat_names: Chat names.
        """
        await self._conn.executemany(
            'DELETE FROM greetings WHERE chat_name = ?',
            [(i,) for i in chat_names],
        )
        await self._conn.commit()

    async def load(self) -> None:
        """Opens the database. Creates the file, its parent directories and the table if needed.

        If the database is already open, it is not opened again.
        """
        if self._db is None:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._db = await aiosqlite.connect(self._path)
        await self._db.execute(
            'CREATE TABLE IF NOT EXISTS greetings ('
            'chat_name TEXT PRIMARY KEY, ts INTEGER NOT NULL)',
        )
        await self._db.commit()

    async def close(self) -> None:
        """Closes the database. Does nothing if it is not open.

        The cache can be opened again with :meth:`load`.
        """
        if self._db is not None:
            await self._db.close()
            self._db = None

    @classmethod
    async def from_db(cls, path: Path | str) -> Self:
        """Creates a cache and loads it, so it is ready to use.

        :param path: Path to the database file.
        """
        instance = cls(path)
        await instance.load()
        return instance

    @property
    def _conn(self) -> aiosqlite.Connection:
        """Open connection to the database.

        :raises RuntimeError: If the database is not loaded.
        """
        if self._db is None:
            raise RuntimeError('Database is not loaded. Call .load() first.')
        return self._db
