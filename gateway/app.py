"""应用装配：把配置、Provider 注册表、缓存、Router 组装成一个可用的网关。"""

from __future__ import annotations

from pathlib import Path

from gateway.cache.base import BaseCache, NullCache
from gateway.cache.sqlite_cache import SQLiteCache
from gateway.config import GatewayConfig, load_config
from gateway.logging_utils import get_logger, setup_logging
from gateway.providers.registry import ProviderRegistry, build_registry
from gateway.router.router import Router

logger = get_logger("app")


class GatewayApp:
    """网关运行时容器，负责生命周期管理。"""

    def __init__(self, config: GatewayConfig) -> None:
        self.config = config
        self.registry: ProviderRegistry = build_registry(config.providers)
        self.cache: BaseCache = self._build_cache(config)
        self.router = Router(config, self.registry, self.cache)

    @staticmethod
    def _build_cache(config: GatewayConfig) -> BaseCache:
        if not config.cache.enabled:
            return NullCache()
        return SQLiteCache(config.cache.path, config.cache.ttl_seconds)

    async def startup(self) -> None:
        await self.cache.initialize()
        await self.registry.initialize_all()
        logger.info("网关启动完成，可用 Provider：%s", list(self.registry.names()))

    async def shutdown(self) -> None:
        await self.registry.close_all()
        await self.cache.close()
        logger.info("网关已关闭")


def create_app(
    config_path: str | Path = "config.yaml",
    env_path: str | Path = ".env",
) -> GatewayApp:
    """加载配置、初始化日志并创建应用实例。"""
    config = load_config(config_path, env_path)
    setup_logging(level=config.logging.level, log_dir=config.logging.dir)
    return GatewayApp(config)
