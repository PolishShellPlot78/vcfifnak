"""Provider 统一接口。

任何模型（API / 本地 / 浏览器自动化）都实现这个抽象基类，
新增模型只需新增一个子类（或复用通用实现 + 配置）。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator

from gateway.config.schema import ProviderConfig
from gateway.models import ChatRequest, ChatResponse


class BaseProvider(ABC):
    """所有 Provider 必须遵守的统一接口。"""

    def __init__(self, name: str, config: ProviderConfig) -> None:
        self.name = name
        self.config = config

    @abstractmethod
    async def initialize(self) -> None:
        """初始化资源（建立连接池、启动浏览器等）。可重复调用且幂等。"""

    @abstractmethod
    async def ask(self, request: ChatRequest) -> ChatResponse:
        """发起一次非流式请求并返回统一响应。"""

    async def ask_stream(self, request: ChatRequest) -> AsyncIterator[str]:
        """流式请求，逐块产出文本增量。

        默认实现：退化为一次性返回（不支持真正流式的 Provider 也能工作）。
        子类可覆盖以实现真正的流式输出。
        """
        response = await self.ask(request)
        yield response.text

    @abstractmethod
    async def health_check(self) -> bool:
        """健康检查：Provider 当前是否可用。"""

    @abstractmethod
    async def close(self) -> None:
        """释放资源。"""
