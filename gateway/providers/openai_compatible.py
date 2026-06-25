"""通用 OpenAI 兼容 Provider。

DeepSeek / Gemini(兼容模式) / Groq / Qwen(DashScope) / OpenRouter / 本地 Ollama 等
都遵循同一套 chat/completions 接口，因此共用这一个实现，仅靠配置区分。
新增此类模型 = 在 config.yaml 加一段，无需改代码。
"""

from __future__ import annotations

import time
from collections.abc import AsyncIterator
from typing import Any

import httpx

from gateway.config.schema import ProviderConfig
from gateway.logging_utils import get_logger
from gateway.models import (
    ChatRequest,
    ChatResponse,
    ProviderAuthError,
    ProviderError,
    ProviderRateLimited,
    ProviderTimeout,
    ProviderUnavailable,
    Usage,
)
from gateway.providers.base import BaseProvider

logger = get_logger("provider.openai")


class OpenAICompatibleProvider(BaseProvider):
    """基于 httpx 的异步 OpenAI 兼容客户端。"""

    def __init__(self, name: str, config: ProviderConfig) -> None:
        super().__init__(name, config)
        self._client: httpx.AsyncClient | None = None

    async def initialize(self) -> None:
        if self._client is not None:
            return
        if not self.config.base_url:
            raise ProviderUnavailable(
                f"Provider「{self.name}」缺少 base_url", provider=self.name
            )
        headers = {"Content-Type": "application/json"}
        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"
        self._client = httpx.AsyncClient(
            base_url=self.config.base_url.rstrip("/"),
            headers=headers,
            timeout=self.config.timeout,
        )

    def _build_payload(self, request: ChatRequest) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": request.model or self.config.model,
            "messages": [
                {"role": m.role.value, "content": m.content} for m in request.messages
            ],
            "temperature": request.temperature,
        }
        if request.max_tokens is not None:
            payload["max_tokens"] = request.max_tokens
        # 配置级 extra 先合并，请求级 extra 后合并（请求优先）。
        payload.update(self.config.extra)
        payload.update(request.extra)
        return payload

    async def ask(self, request: ChatRequest) -> ChatResponse:
        if self._client is None:
            await self.initialize()
        assert self._client is not None

        payload = self._build_payload(request)
        start = time.perf_counter()
        try:
            resp = await self._client.post("/chat/completions", json=payload)
        except httpx.TimeoutException as exc:
            raise ProviderTimeout(
                f"Provider「{self.name}」请求超时", provider=self.name
            ) from exc
        except httpx.HTTPError as exc:
            raise ProviderError(
                f"Provider「{self.name}」网络错误：{exc}", provider=self.name
            ) from exc

        self._raise_for_status(resp)
        latency_ms = int((time.perf_counter() - start) * 1000)
        return self._parse_response(resp.json(), request, latency_ms)

    def _raise_for_status(self, resp: httpx.Response) -> None:
        if resp.status_code < 400:
            return
        text = resp.text[:500]
        if resp.status_code in (401, 403):
            raise ProviderAuthError(
                f"Provider「{self.name}」鉴权失败（{resp.status_code}）：{text}",
                provider=self.name,
            )
        if resp.status_code == 429:
            raise ProviderRateLimited(
                f"Provider「{self.name}」触发限流（429）：{text}", provider=self.name
            )
        raise ProviderError(
            f"Provider「{self.name}」返回错误（{resp.status_code}）：{text}",
            provider=self.name,
        )

    def _parse_response(
        self, data: dict[str, Any], request: ChatRequest, latency_ms: int
    ) -> ChatResponse:
        try:
            text = data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError(
                f"Provider「{self.name}」响应格式异常", provider=self.name
            ) from exc

        usage_raw = data.get("usage") or {}
        usage = Usage(
            prompt_tokens=usage_raw.get("prompt_tokens"),
            completion_tokens=usage_raw.get("completion_tokens"),
            total_tokens=usage_raw.get("total_tokens"),
        )
        return ChatResponse(
            text=text,
            provider=self.name,
            model=data.get("model") or request.model or self.config.model or "unknown",
            usage=usage,
            latency_ms=latency_ms,
            raw=data,
        )

    async def ask_stream(self, request: ChatRequest) -> AsyncIterator[str]:
        if self._client is None:
            await self.initialize()
        assert self._client is not None

        payload = self._build_payload(request)
        payload["stream"] = True
        try:
            async with self._client.stream(
                "POST", "/chat/completions", json=payload
            ) as resp:
                self._raise_for_status(resp)
                async for line in resp.aiter_lines():
                    chunk = self._parse_sse_line(line)
                    if chunk:
                        yield chunk
        except httpx.TimeoutException as exc:
            raise ProviderTimeout(
                f"Provider「{self.name}」流式请求超时", provider=self.name
            ) from exc

    @staticmethod
    def _parse_sse_line(line: str) -> str | None:
        """解析一行 SSE 数据，提取增量文本。"""
        import json

        line = line.strip()
        if not line or not line.startswith("data:"):
            return None
        data = line[len("data:"):].strip()
        if data == "[DONE]":
            return None
        try:
            obj = json.loads(data)
            return obj["choices"][0]["delta"].get("content")
        except (json.JSONDecodeError, KeyError, IndexError, TypeError):
            return None

    async def health_check(self) -> bool:
        try:
            await self.ask(
                ChatRequest.from_prompt("ping", max_tokens=1, temperature=0)
            )
            return True
        except ProviderError as exc:
            logger.warning("Provider「%s」健康检查失败：%s", self.name, exc)
            return False

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None
