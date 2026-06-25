"""统一的对话请求 / 响应数据模型。

所有 Provider 都以这套结构作为输入输出，与具体厂商解耦。
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class Role(str, Enum):
    """消息角色。"""

    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"


class ChatMessage(BaseModel):
    """单条对话消息。"""

    role: Role
    content: str


class ChatRequest(BaseModel):
    """发往 Provider 的统一请求。

    注意：``model`` 留空时由 Provider 使用其配置中的默认模型。
    """

    messages: list[ChatMessage]
    model: str | None = None
    temperature: float = 0.7
    max_tokens: int | None = None
    stream: bool = False
    # 透传给底层 API 的额外参数（如 top_p、stop 等），不同厂商各取所需。
    extra: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_prompt(
        cls,
        prompt: str,
        *,
        system: str | None = None,
        **kwargs: Any,
    ) -> ChatRequest:
        """便捷构造：从单条 prompt（可选 system）生成请求。"""
        messages: list[ChatMessage] = []
        if system:
            messages.append(ChatMessage(role=Role.SYSTEM, content=system))
        messages.append(ChatMessage(role=Role.USER, content=prompt))
        return cls(messages=messages, **kwargs)


class Usage(BaseModel):
    """词元用量统计（尽力而为，部分 Provider 可能不返回）。"""

    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None


class ChatResponse(BaseModel):
    """Provider 返回的统一响应。"""

    text: str
    provider: str
    model: str
    usage: Usage = Field(default_factory=Usage)
    latency_ms: int = 0
    cached: bool = False
    # 原始响应体，仅在 include_raw 开启或调试时使用，默认不回传给客户端。
    raw: dict[str, Any] | None = None
