"""OpenAICompatibleProvider 测试：用 httpx MockTransport，不发起真实网络请求。"""

from __future__ import annotations

import httpx
import pytest

from gateway.config.schema import ProviderConfig
from gateway.models import (
    ChatRequest,
    ProviderAuthError,
    ProviderRateLimited,
)
from gateway.providers.openai_compatible import OpenAICompatibleProvider


def _provider_with_transport(handler) -> OpenAICompatibleProvider:
    cfg = ProviderConfig(base_url="http://mock/v1", api_key="k", model="m")
    provider = OpenAICompatibleProvider("mock", cfg)
    provider._client = httpx.AsyncClient(
        base_url="http://mock/v1",
        headers={"Authorization": "Bearer k"},
        transport=httpx.MockTransport(handler),
    )
    return provider


async def test_ask_parses_response() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "model": "m",
                "choices": [{"message": {"content": "你好世界"}}],
                "usage": {"prompt_tokens": 3, "completion_tokens": 5, "total_tokens": 8},
            },
        )

    provider = _provider_with_transport(handler)
    resp = await provider.ask(ChatRequest.from_prompt("hi"))
    assert resp.text == "你好世界"
    assert resp.provider == "mock"
    assert resp.usage.total_tokens == 8
    await provider.close()


async def test_payload_uses_default_model() -> None:
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        captured.update(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "x"}}]})

    provider = _provider_with_transport(handler)
    await provider.ask(ChatRequest.from_prompt("hi"))
    assert captured["model"] == "m"  # 未指定 model 时使用配置默认值
    await provider.close()


async def test_auth_error_raised() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, text="unauthorized")

    provider = _provider_with_transport(handler)
    with pytest.raises(ProviderAuthError):
        await provider.ask(ChatRequest.from_prompt("hi"))
    await provider.close()


async def test_rate_limit_raised() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, text="too many requests")

    provider = _provider_with_transport(handler)
    with pytest.raises(ProviderRateLimited):
        await provider.ask(ChatRequest.from_prompt("hi"))
    await provider.close()
