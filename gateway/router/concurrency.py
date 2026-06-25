"""并发执行引擎。

支持三种模式：
- sequential：依次执行，先成功的也要等全部跑完（用于需要全部结果时的稳妥模式）
- parallel：同时执行，全部返回（ask_all 默认）
- race：谁先成功用谁（省时间，但对计费不友好，需用户显式开启）
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from enum import Enum
from typing import TypeVar

T = TypeVar("T")


class ExecutionMode(str, Enum):
    SEQUENTIAL = "sequential"
    PARALLEL = "parallel"
    RACE = "race"


async def run_many(
    tasks: list[Callable[[], Awaitable[T]]],
    mode: ExecutionMode,
    *,
    max_parallel: int = 5,
) -> list[T | Exception]:
    """按指定模式执行一组任务。

    返回与输入等长的结果列表；失败的任务以其异常对象占位（不会中断其它任务）。
    race 模式下返回单元素列表：第一个成功的结果。
    """
    if mode is ExecutionMode.SEQUENTIAL:
        results: list[T | Exception] = []
        for task in tasks:
            try:
                results.append(await task())
            except Exception as exc:  # noqa: BLE001 —— 容错：单任务失败不影响整体
                results.append(exc)
        return results

    if mode is ExecutionMode.PARALLEL:
        semaphore = asyncio.Semaphore(max_parallel)

        async def _guarded(t: Callable[[], Awaitable[T]]) -> T:
            async with semaphore:
                return await t()

        return list(
            await asyncio.gather(
                *(_guarded(t) for t in tasks), return_exceptions=True
            )
        )

    if mode is ExecutionMode.RACE:
        return await _run_race(tasks)

    raise ValueError(f"未知的执行模式：{mode}")


async def _run_race(tasks: list[Callable[[], Awaitable[T]]]) -> list[T | Exception]:
    """竞速：返回第一个成功完成的结果，取消其余任务。"""
    pending = {asyncio.create_task(t()) for t in tasks}
    last_error: Exception = RuntimeError("没有任何任务被执行")
    while pending:
        done, pending = await asyncio.wait(
            pending, return_when=asyncio.FIRST_COMPLETED
        )
        for finished in done:
            exc = finished.exception()
            if exc is None:
                for p in pending:
                    p.cancel()
                return [finished.result()]
            last_error = exc
    return [last_error]
