"""统一异常类型。

容错与路由逻辑依赖这些分类来决定「重试」「切换备用」还是「直接报错」。
"""

from __future__ import annotations


class GatewayError(Exception):
    """网关相关错误的基类。"""


class ProviderError(GatewayError):
    """Provider 层错误基类，携带出错的 provider 名称。"""

    def __init__(self, message: str, *, provider: str | None = None) -> None:
        super().__init__(message)
        self.provider = provider


class ProviderTimeout(ProviderError):
    """请求超时，通常可重试或切换备用。"""


class ProviderAuthError(ProviderError):
    """鉴权失败（api_key 缺失或无效），重试无意义，应提示用户。"""


class ProviderRateLimited(ProviderError):
    """触发限流，建议退避后重试或切换备用。"""


class ProviderUnavailable(ProviderError):
    """Provider 不可用（未配置、服务宕机、健康检查失败等）。"""
