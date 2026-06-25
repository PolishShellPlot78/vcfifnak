"""MCP Server 层：向编程平台暴露 MCP 工具，最终都调用 Router。"""

from gateway.server.build import build_server

__all__ = ["build_server"]
