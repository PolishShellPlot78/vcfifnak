"""Provider 注册表与工厂。

根据 config.providers 构建 Provider 实例；按 type 分派到对应实现。
新增一种「异格式」Provider（如 Anthropic 原生、浏览器自动化）只需在
_PROVIDER_TYPES 注册一个新 type 即可。
"""

from __future__ import annotations

from collections.abc import Iterable

from gateway.config.schema import ProviderConfig
from gateway.logging_utils import get_logger
from gateway.models import ProviderUnavailable
from gateway.providers.base import BaseProvider
from gateway.providers.openai_compatible import OpenAICompatibleProvider

logger = get_logger("provider.registry")

# type 名 -> Provider 实现类。后续新增「异格式」Provider 在此登记。
_PROVIDER_TYPES: dict[str, type[BaseProvider]] = {
    "openai_compatible": OpenAICompatibleProvider,
}


def _create_provider(name: str, config: ProviderConfig) -> BaseProvider:
    cls = _PROVIDER_TYPES.get(config.type)
    if cls is None:
        raise ProviderUnavailable(
            f"未知的 Provider 类型「{config.type}」（provider={name}）", provider=name
        )
    return cls(name, config)


class ProviderRegistry:
    """持有所有已构建的 Provider，供 Router 取用。"""

    def __init__(self, providers: dict[str, BaseProvider]) -> None:
        self._providers = providers

    def names(self) -> Iterable[str]:
        return self._providers.keys()

    def has(self, name: str) -> bool:
        return name in self._providers

    def get(self, name: str) -> BaseProvider:
        provider = self._providers.get(name)
        if provider is None:
            raise ProviderUnavailable(f"Provider「{name}」未注册或未配置", provider=name)
        return provider

    async def initialize_all(self) -> None:
        for provider in self._providers.values():
            await provider.initialize()

    async def close_all(self) -> None:
        for provider in self._providers.values():
            await provider.close()


def build_registry(
    provider_configs: dict[str, ProviderConfig],
    *,
    skip_unconfigured: bool = True,
) -> ProviderRegistry:
    """根据配置构建注册表。

    skip_unconfigured=True 时，跳过缺少 base_url / api_key 的 Provider，
    避免因为某个模型没配密钥导致整个网关起不来。
    """
    providers: dict[str, BaseProvider] = {}
    for name, cfg in provider_configs.items():
        if skip_unconfigured and not cfg.is_configured:
            logger.warning("Provider「%s」未完整配置（缺 base_url 或 api_key），已跳过", name)
            continue
        providers[name] = _create_provider(name, cfg)
    logger.info("已注册 %d 个 Provider：%s", len(providers), list(providers.keys()))
    return ProviderRegistry(providers)
