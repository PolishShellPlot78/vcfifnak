"""浏览器自动化 Provider —— V2 插件占位实现。

本文件刻意只保留接口与预留逻辑，不实现真正的网页自动化，原因见包文档。
V2 实现时，BrowserManager 负责浏览器实例池与登录态（Cookie / Profile）持久化，
本类负责「打开页面 -> 输入 prompt -> 等待回复 -> 提取文本」。
"""

from __future__ import annotations

from gateway.config.schema import ProviderConfig
from gateway.models import ChatRequest, ChatResponse, ProviderUnavailable
from gateway.providers.base import BaseProvider


class BrowserProvider(BaseProvider):
    """通过浏览器自动化访问免费网页版模型（尚未实现）。"""

    def __init__(self, name: str, config: ProviderConfig) -> None:
        super().__init__(name, config)
        # V2：在此持有 BrowserManager / 页面对象 / 平台适配器。

    async def initialize(self) -> None:
        # V2：启动浏览器、恢复对应平台的登录态。
        raise ProviderUnavailable(
            "BrowserProvider 为 V2 计划功能，当前版本尚未实现", provider=self.name
        )

    async def ask(self, request: ChatRequest) -> ChatResponse:
        raise ProviderUnavailable(
            "BrowserProvider 为 V2 计划功能，当前版本尚未实现", provider=self.name
        )

    async def health_check(self) -> bool:
        return False

    async def close(self) -> None:
        return None
