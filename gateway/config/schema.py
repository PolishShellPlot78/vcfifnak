"""配置数据结构（pydantic 模型，带类型校验）。"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ProviderConfig(BaseModel):
    """单个 Provider 的配置。"""

    type: str = "openai_compatible"
    base_url: str | None = None
    api_key: str | None = None
    model: str | None = None
    temperature: float = 0.7
    timeout: int = 60
    tags: list[str] = Field(default_factory=list)
    # 透传给底层 API 的额外参数。
    extra: dict = Field(default_factory=dict)

    @property
    def is_configured(self) -> bool:
        """是否已具备最基本的可用条件（有 base_url，且 api_key 非空占位）。"""
        if not self.base_url:
            return False
        return bool(self.api_key)


class RouterConfig(BaseModel):
    default: str
    fallback: list[str] = Field(default_factory=list)


class ResponseConfig(BaseModel):
    concise: bool = True
    max_tokens: int = 1024
    include_raw: bool = False


class CacheConfig(BaseModel):
    enabled: bool = True
    backend: Literal["sqlite"] = "sqlite"
    path: str = "cache.sqlite"
    ttl_seconds: int = 86400
    cache_random: bool = False


class ConcurrencyConfig(BaseModel):
    default_mode: Literal["sequential", "parallel", "race"] = "parallel"
    max_parallel: int = 5


class AggregatorConfig(BaseModel):
    mode: Literal["concat", "summarize"] = "summarize"
    summarizer: str | None = None


class LoggingConfig(BaseModel):
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    dir: str = "logs"


class GatewayConfig(BaseModel):
    """网关总配置。"""

    providers: dict[str, ProviderConfig] = Field(default_factory=dict)
    router: RouterConfig
    response: ResponseConfig = Field(default_factory=ResponseConfig)
    cache: CacheConfig = Field(default_factory=CacheConfig)
    concurrency: ConcurrencyConfig = Field(default_factory=ConcurrencyConfig)
    aggregator: AggregatorConfig = Field(default_factory=AggregatorConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
