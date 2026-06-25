"""并发执行引擎三种模式测试。"""

from __future__ import annotations

import asyncio

from gateway.router.concurrency import ExecutionMode, run_many


def _ok(value):
    async def _task():
        return value

    return _task


def _boom():
    async def _task():
        raise RuntimeError("失败")

    return _task


def _slow(value, delay):
    async def _task():
        await asyncio.sleep(delay)
        return value

    return _task


async def test_parallel_returns_all() -> None:
    results = await run_many([_ok(1), _ok(2), _ok(3)], ExecutionMode.PARALLEL)
    assert results == [1, 2, 3]


async def test_parallel_captures_exceptions() -> None:
    results = await run_many([_ok(1), _boom()], ExecutionMode.PARALLEL)
    assert results[0] == 1
    assert isinstance(results[1], Exception)


async def test_sequential_order() -> None:
    results = await run_many([_ok("x"), _ok("y")], ExecutionMode.SEQUENTIAL)
    assert results == ["x", "y"]


async def test_race_returns_first_success() -> None:
    results = await run_many(
        [_slow("fast", 0.01), _slow("slow", 0.2)], ExecutionMode.RACE
    )
    assert results == ["fast"]


async def test_race_skips_failures() -> None:
    results = await run_many([_boom(), _slow("ok", 0.01)], ExecutionMode.RACE)
    assert results == ["ok"]
