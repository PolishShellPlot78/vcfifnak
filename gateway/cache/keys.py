"""缓存键计算。

关键：键必须包含 provider + model + 关键参数 + prompt，
否则不同模型 / 不同温度的请求会互相串味。
"""

from __future__ import annotations

import hashlib
import json

from gateway.models import ChatRequest


def make_cache_key(provider: str, request: ChatRequest) -> str:
    """生成稳定的缓存键。"""
    payload = {
        "provider": provider,
        "model": request.model,
        "temperature": request.temperature,
        "max_tokens": request.max_tokens,
        "messages": [
            {"role": m.role.value, "content": m.content} for m in request.messages
        ],
        "extra": request.extra,
    }
    blob = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()
