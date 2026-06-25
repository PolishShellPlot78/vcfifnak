"""缓存键与 SQLite 缓存测试。"""

from __future__ import annotations

from pathlib import Path

from gateway.cache import SQLiteCache, make_cache_key
from gateway.models import ChatRequest, ChatResponse


def test_cache_key_differs_by_provider_and_model() -> None:
    req = ChatRequest.from_prompt("你好", temperature=0)
    req_other_model = req.model_copy(update={"model": "other"})
    assert make_cache_key("a", req) != make_cache_key("b", req)
    assert make_cache_key("a", req) != make_cache_key("a", req_other_model)
    # 同 provider + 同请求 -> 同键（稳定）
    assert make_cache_key("a", req) == make_cache_key("a", req)


async def test_sqlite_set_get_roundtrip(tmp_path: Path) -> None:
    cache = SQLiteCache(str(tmp_path / "c.sqlite"), ttl_seconds=3600)
    await cache.initialize()
    resp = ChatResponse(text="结果", provider="a", model="m")
    await cache.set("k1", resp)

    got = await cache.get("k1")
    assert got is not None
    assert got.text == "结果"
    assert got.cached is True  # 命中缓存应标记 cached
    await cache.close()


async def test_sqlite_ttl_expiry(tmp_path: Path) -> None:
    cache = SQLiteCache(str(tmp_path / "c.sqlite"), ttl_seconds=0)
    await cache.initialize()
    # ttl=0 表示不过期（expire_at=None），应能取回
    await cache.set("k", ChatResponse(text="x", provider="a", model="m"))
    assert await cache.get("k") is not None
    await cache.close()


async def test_sqlite_miss_returns_none(tmp_path: Path) -> None:
    cache = SQLiteCache(str(tmp_path / "c.sqlite"), ttl_seconds=3600)
    await cache.initialize()
    assert await cache.get("不存在") is None
    await cache.close()
