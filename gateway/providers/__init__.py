"""Provider 层：统一接口与具体实现，与 MCP / Router 解耦。"""

from gateway.providers.base import BaseProvider
from gateway.providers.openai_compatible import OpenAICompatibleProvider
from gateway.providers.registry import ProviderRegistry, build_registry

__all__ = [
    "BaseProvider",
    "OpenAICompatibleProvider",
    "ProviderRegistry",
    "build_registry",
]
