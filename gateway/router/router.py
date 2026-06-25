"""Router：系统大脑。

V1 策略：显式路由 + 规则兜底。
- 客户端可直接指定 provider；未指定走 router.default。
- 指定 / 默认 provider 失败时，按 router.fallback 依次切换（容错）。
- 鉴权失败不重试（重试无意义），超时 / 限流 / 不可用才切换。
"""

from __future__ import annotations

from gateway.cache.base import BaseCache
from gateway.cache.keys import make_cache_key
from gateway.config.schema import GatewayConfig
from gateway.logging_utils import get_logger
from gateway.models import (
    ChatRequest,
    ChatResponse,
    ProviderAuthError,
    ProviderError,
    ProviderUnavailable,
)
from gateway.providers.base import BaseProvider
from gateway.providers.registry import ProviderRegistry
from gateway.router.aggregator import AnswerAggregator
from gateway.router.concurrency import ExecutionMode, run_many

logger = get_logger("router")


class Router:
    def __init__(
        self,
        config: GatewayConfig,
        registry: ProviderRegistry,
        cache: BaseCache,
    ) -> None:
        self._config = config
        self._registry = registry
        self._cache = cache

        summarizer_name = config.aggregator.summarizer
        summarizer: BaseProvider | None = None
        if summarizer_name and registry.has(summarizer_name):
            summarizer = registry.get(summarizer_name)
        self._aggregator = AnswerAggregator(config.aggregator, summarizer)

    # ---------- 单 Provider 调用（带缓存 + 容错切换）----------
    async def ask(
        self, request: ChatRequest, provider: str | None = None
    ) -> ChatResponse:
        """调用单个 Provider；失败按 fallback 链切换。"""
        chain = self._resolve_chain(provider)
        last_error: Exception = ProviderUnavailable("没有可用的 Provider")

        for name in chain:
            if not self._registry.has(name):
                logger.warning("Provider「%s」不在注册表，跳过", name)
                continue
            try:
                return await self._ask_one(name, request)
            except ProviderAuthError as exc:
                # 鉴权失败重试无意义，但仍尝试下一个备用 Provider。
                logger.error("Provider「%s」鉴权失败：%s", name, exc)
                last_error = exc
            except ProviderError as exc:
                logger.warning("Provider「%s」失败，尝试切换备用：%s", name, exc)
                last_error = exc

        raise last_error

    async def _ask_one(self, name: str, request: ChatRequest) -> ChatResponse:
        provider = self._registry.get(name)
        cache_key = make_cache_key(name, request)

        if self._should_use_cache(request):
            cached = await self._cache.get(cache_key)
            if cached is not None:
                logger.info("缓存命中：provider=%s", name)
                return self._apply_response_policy(cached)

        response = await provider.ask(request)

        if self._should_use_cache(request):
            await self._cache.set(cache_key, response)

        return self._apply_response_policy(response)

    # ---------- 多 Provider 调用（并发 + 聚合）----------
    async def ask_all(
        self,
        request: ChatRequest,
        providers: list[str] | None = None,
        mode: ExecutionMode | None = None,
    ) -> tuple[str, list[ChatResponse]]:
        """并发调用多个 Provider，返回（聚合结果，各模型原始响应）。"""
        names = providers or list(self._registry.names())
        names = [n for n in names if self._registry.has(n)]
        if not names:
            raise ProviderUnavailable("没有可用于 ask_all 的 Provider")

        exec_mode = mode or ExecutionMode(self._config.concurrency.default_mode)
        tasks = [self._make_task(n, request) for n in names]
        results = await run_many(
            tasks, exec_mode, max_parallel=self._config.concurrency.max_parallel
        )

        responses: list[ChatResponse] = []
        for name, res in zip(names, results):
            if isinstance(res, ChatResponse):
                responses.append(res)
            elif isinstance(res, Exception):
                logger.warning("ask_all 中 Provider「%s」失败：%s", name, res)

        prompt = request.messages[-1].content if request.messages else ""
        aggregated = await self._aggregator.aggregate(prompt, responses)
        return aggregated, responses

    def _make_task(self, name: str, request: ChatRequest):
        async def _task() -> ChatResponse:
            return await self._ask_one(name, request)

        return _task

    # ---------- 辅助 ----------
    def _resolve_chain(self, provider: str | None) -> list[str]:
        """构造「主选 + 备用」的尝试顺序，去重并保持顺序。"""
        primary = provider or self._config.router.default
        chain = [primary, *self._config.router.fallback]
        seen: set[str] = set()
        ordered: list[str] = []
        for name in chain:
            if name and name not in seen:
                seen.add(name)
                ordered.append(name)
        return ordered

    def _should_use_cache(self, request: ChatRequest) -> bool:
        if not self._config.cache.enabled:
            return False
        if request.temperature > 0 and not self._config.cache.cache_random:
            return False
        return True

    def _apply_response_policy(self, response: ChatResponse) -> ChatResponse:
        """按 response 配置决定是否剥离 raw 全文（控制返回词元）。"""
        if not self._config.response.include_raw:
            return response.model_copy(update={"raw": None})
        return response
