"""Async SQLite storage for subscriptions and seen items."""

from __future__ import annotations

from datetime import datetime, timezone

import aiosqlite

_SCHEMA = """
CREATE TABLE IF NOT EXISTS subscriptions (
    chat_id INTEGER NOT NULL,
    topic   TEXT    NOT NULL,
    PRIMARY KEY (chat_id, topic)
);
CREATE TABLE IF NOT EXISTS seen_items (
    hash       TEXT PRIMARY KEY,
    url        TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


class Database:
    """Thin async wrapper over a single aiosqlite connection."""

    def __init__(self, path: str) -> None:
        self._path = path
        self._conn: aiosqlite.Connection | None = None

    @property
    def _connection(self) -> aiosqlite.Connection:
        if self._conn is None:
            raise RuntimeError("Database is not connected. Call connect() first.")
        return self._conn

    async def connect(self) -> None:
        self._conn = await aiosqlite.connect(self._path)
        self._conn.row_factory = aiosqlite.Row
        await self._conn.executescript(_SCHEMA)
        await self._conn.commit()

    async def close(self) -> None:
        if self._conn is not None:
            await self._conn.close()
            self._conn = None

    async def subscribe(self, chat_id: int, topic: str) -> bool:
        """Return True if a new subscription was created (False if it already existed)."""
        cursor = await self._connection.execute(
            "INSERT OR IGNORE INTO subscriptions(chat_id, topic) VALUES (?, ?)",
            (chat_id, topic),
        )
        await self._connection.commit()
        return cursor.rowcount > 0

    async def unsubscribe(self, chat_id: int, topic: str) -> bool:
        cursor = await self._connection.execute(
            "DELETE FROM subscriptions WHERE chat_id = ? AND topic = ?",
            (chat_id, topic),
        )
        await self._connection.commit()
        return cursor.rowcount > 0

    async def list_topics_for_chat(self, chat_id: int) -> list[str]:
        async with self._connection.execute(
            "SELECT topic FROM subscriptions WHERE chat_id = ? ORDER BY topic",
            (chat_id,),
        ) as cursor:
            rows = await cursor.fetchall()
        return [row["topic"] for row in rows]

    async def get_subscribers(self, topic: str) -> list[int]:
        async with self._connection.execute(
            "SELECT chat_id FROM subscriptions WHERE topic = ?", (topic,)
        ) as cursor:
            rows = await cursor.fetchall()
        return [row["chat_id"] for row in rows]

    async def topics_with_subscribers(self) -> list[str]:
        async with self._connection.execute(
            "SELECT DISTINCT topic FROM subscriptions ORDER BY topic"
        ) as cursor:
            rows = await cursor.fetchall()
        return [row["topic"] for row in rows]

    async def is_seen(self, item_hash: str) -> bool:
        async with self._connection.execute(
            "SELECT 1 FROM seen_items WHERE hash = ?", (item_hash,)
        ) as cursor:
            return await cursor.fetchone() is not None

    async def mark_seen(self, item_hash: str, url: str) -> None:
        await self._connection.execute(
            "INSERT OR IGNORE INTO seen_items(hash, url, created_at) VALUES (?, ?, ?)",
            (item_hash, url, datetime.now(timezone.utc).isoformat()),
        )
        await self._connection.commit()
