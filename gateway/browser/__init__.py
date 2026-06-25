"""浏览器自动化 Provider（V2 插件占位）。

定位：可选实验插件，仅供个人本地使用。通过 Playwright 驱动 ChatGPT / Gemini /
Kimi / Qwen 等免费网页版。注意其固有风险：违反服务条款、易封号、DOM 易变、
难以并发。因此不进入 V1 核心路径，默认不启用。
"""

from gateway.browser.provider import BrowserProvider

__all__ = ["BrowserProvider"]
