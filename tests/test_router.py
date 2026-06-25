"""Router 路由、容错切换与多模型聚合测试。"""

from __future__ import annotations

import pytest

from gateway.models import ChatRequest, ProviderTimeout, ProviderUnavailable
from gateway.router.concurrency import ExecutionMode

from tests.conftest import MockProvider, ProviderConfig, make_config


def _mp(name: str, **kw) -> MockProvider:
    return MockProvider(name, ProviderConfig(model=name), **kw)


async def test_explicit_provider(make_router) -> None:
    router = make_router({"a": _mp("a"), "b": _mp("b")})
    resp = await router.ask(ChatRequest.from_prompt("hi"), provider="b")
    assert resp.provider == "b"


async def test_default_provider(make_router) -> None:
    router = make_router({"a": _mp("a"), "b": _mp("b")})
    resp = await router.ask(ChatRequest.from_prompt("hi"))
    assert resp.provider == "a"  # 配置默认是 a


async def test_fallback_on_failure(make_router) -> None:
    a = _mp("a", fail=ProviderTimeout("超时", provider="a"))
    b = _mp("b")
    router = make_router({"a": a, "b": b})
    resp = await router.ask(ChatRequest.from_prompt("hi"))
    assert resp.provider == "b"  # a 失败应切到备用 b
    assert a.calls == 1 and b.calls == 1


async def test_all_fail_raises(make_router) -> None:
    a = _mp("a", fail=ProviderTimeout("超时", provider="a"))
    b = _mp("b", fail=ProviderTimeout("超时", provider="b"))
    router = make_router({"a": a, "b": b})
    with pytest.raises(ProviderTimeout):
        await router.ask(ChatRequest.from_prompt("hi"))


async def test_ask_all_parallel_concat(make_router) -> None:
    router = make_router({"a": _mp("a", reply="A"), "b": _mp("b", reply="B")})
    aggregated, responses = await router.ask_all(
        ChatRequest.from_prompt("hi"), mode=ExecutionMode.PARALLEL
    )
    assert len(responses) == 2
    assert "a:A" in aggregated and "b:B" in aggregated


async def test_ask_all_skips_failed(make_router) -> None:
    a = _mp("a", reply="A")
    b = _mp("b", fail=ProviderTimeout("超时", provider="b"))
    router = make_router({"a": a, "b": b})
    aggregated, responses = await router.ask_all(
        ChatRequest.from_prompt("hi"), mode=ExecutionMode.PARALLEL
    )
    assert len(responses) == 1  # 失败的 b 被跳过
    assert responses[0].provider == "a"


async def test_ask_all_no_providers_raises(make_router) -> None:
    router = make_router({"a": _mp("a")})
    with pytest.raises(ProviderUnavailable):
        await router.ask_all(ChatRequest.from_prompt("hi"), providers=["不存在"])
