"""数据模型层：统一的请求 / 响应结构与异常类型。"""

from gateway.models.chat import (
    ChatMessage,
    ChatRequest,
    ChatResponse,
    Role,
    Usage,
)
from gateway.models.errors import (
    GatewayError,
    ProviderAuthError,
    ProviderError,
    ProviderRateLimited,
    ProviderTimeout,
    ProviderUnavailable,
)

__all__ = [
    "ChatMessage",
    "ChatRequest",
    "ChatResponse",
    "Role",
    "Usage",
    "GatewayError",
    "ProviderError",
    "ProviderAuthError",
    "ProviderRateLimited",
    "ProviderTimeout",
    "ProviderUnavailable",
]
