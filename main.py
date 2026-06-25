"""通用 AI 网关 MCP —— 启动入口。

默认以 stdio 传输运行，可被 Cursor / Claude Code / Cline 等 MCP 客户端直接拉起。
用法：
    python main.py
"""

from __future__ import annotations

from gateway.app import create_app
from gateway.server import build_server


def main() -> None:
    app = create_app()
    server = build_server(app)
    # stdio 传输：MCP 客户端通过标准输入输出与本服务通信。
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
