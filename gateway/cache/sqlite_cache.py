"""基于 SQLite 的缓存实现（aiosqlite）。

MCP 服务多为 async，SQLite 写入通过 WAL 模式 + 单连接串行化，避免写冲突。
"""

from __future__ import annotations

import time

import aiosqlite

from gateway.cache.base import BaseCache
from gateway.logging_utils import get_logger
from gateway.models import ChatResponse

logger = get_logger("cache.sqlite")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS cache (
    key         TEXT PRIMARY KEY,
    response    TEXT NOT NULL,
    provider    TEXT,
    created_at  REAL NOT NULL,
    expire_at   REAL
);
"""


class SQLiteCache(BaseCache):
    def __init__(self, path: str, ttl_seconds: int) -> None:
        self._path = path
        self._ttl = ttl_seconds
        self._db: aiosqlite.Connection | None = None

    async def initialize(self) -> None:
        if self._db is not None:
            return
        self._db = await aiosqlite.connect(self._path)
        await self._db.execute("PRAGMA journal_mode=WAL;")
        await self._db.execute(_SCHEMA)
        await self._db.commit()

    async def get(self, key: str) -> ChatResponse | None:
        if self._db is None:
            await self.initialize()
        assert self._db is not None

        async with self._db.execute(
            "SELECT response, expire_at FROM cache WHERE key = ?", (key,)
        ) as cursor:
            row = await cursor.fetchone()
        if row is None:
            return None

        response_json, expire_at = row
        if expire_at is not None and expire_at < time.time():
            await self._db.execute("DELETE FROM cache WHERE key = ?", (key,))
            await self._db.commit()
            return None

        response = ChatResponse.model_validate_json(response_json)
        response.cached = True
        return response

    async def set(self, key: str, response: ChatResponse) -> None:
        if self._db is None:
            await self.initialize()
        assert self._db is not None

        now = time.time()
        expire_at = now + self._ttl if self._ttl > 0 else None
        # 缓存内容不保留 raw，节省空间且避免泄露过大原始体。
        to_store = response.model_copy(update={"raw": None, "cached": False})
        await self._db.execute(
            "INSERT OR REPLACE INTO cache (key, response, provider, created_at, expire_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (key, to_store.model_dump_json(), response.provider, now, expire_at),
        )
        await self._db.commit()

    async def close(self) -> None:
        if self._db is not None:
            await self._db.close()
            self._db = None
