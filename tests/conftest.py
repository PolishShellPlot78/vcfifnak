"""测试公共夹具：提供一个不真打网络的 Mock Provider 与现成的 Router。"""

from __future__ import annotations

import pytest

from gateway.cache.base import NullCache
from gateway.config.schema import (
    AggregatorConfig,
    CacheConfig,
    ConcurrencyConfig,
    GatewayConfig,
    ProviderConfig,
    ResponseConfig,
    RouterConfig,
)
from gateway.models import (
    ChatRequest,
    ChatResponse,
    ProviderError,
    ProviderTimeout,
)
from gateway.providers.base import BaseProvider
from gateway.providers.registry import ProviderRegistry
from gateway.router.router import Router


class MockProvider(BaseProvider):
    """可控的假 Provider，用于测试 Router / 缓存 / 聚合，不发起真实网络请求。"""

    def __init__(self, name: str, config: ProviderConfig, *, reply: str = "ok",
                 fail: Exception | None = None) -> None:
        super().__init__(name, config)
        self.reply = reply
        self.fail = fail
        self.calls = 0

    async def initialize(self) -> None:
        return None

    async def ask(self, request: ChatRequest) -> ChatResponse:
        self.calls += 1
        if self.fail is not None:
            raise self.fail
        return ChatResponse(
            text=f"{self.name}:{self.reply}",
            provider=self.name,
            model=self.config.model or "mock",
        )

    async def health_check(self) -> bool:
        return self.fail is None

    async def close(self) -> None:
        return None


def make_config(**overrides) -> GatewayConfig:
    base = GatewayConfig(
        providers={
            "a": ProviderConfig(base_url="http://x", api_key="k", model="ma"),
            "b": ProviderConfig(base_url="http://y", api_key="k", model="mb"),
        },
        router=RouterConfig(default="a", fallback=["b"]),
        response=ResponseConfig(),
        cache=CacheConfig(enabled=False),
        concurrency=ConcurrencyConfig(),
        aggregator=AggregatorConfig(mode="concat", summarizer=None),
    )
    return base.model_copy(update=overrides)


@pytest.fixture
def make_router():
    """返回一个工厂：传入 {provider名: MockProvider} 与配置，得到 Router。"""

    def _factory(providers: dict[str, MockProvider], config: GatewayConfig | None = None):
        cfg = config or make_config()
        registry = ProviderRegistry(dict(providers))
        return Router(cfg, registry, NullCache())

    return _factory


__all__ = [
    "MockProvider",
    "make_config",
    "make_router",
    "ChatRequest",
    "ProviderError",
    "ProviderTimeout",
    "ProviderConfig",
]
