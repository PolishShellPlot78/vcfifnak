"""缓存抽象接口与空实现。"""

from __future__ import annotations

from abc import ABC, abstractmethod

from gateway.models import ChatResponse


class BaseCache(ABC):
    """缓存统一接口。"""

    @abstractmethod
    async def initialize(self) -> None: ...

    @abstractmethod
    async def get(self, key: str) -> ChatResponse | None: ...

    @abstractmethod
    async def set(self, key: str, response: ChatResponse) -> None: ...

    @abstractmethod
    async def close(self) -> None: ...


class NullCache(BaseCache):
    """禁用缓存时使用的空实现。"""

    async def initialize(self) -> None:
        return None

    async def get(self, key: str) -> ChatResponse | None:
        return None

    async def set(self, key: str, response: ChatResponse) -> None:
        return None

    async def close(self) -> None:
        return None
