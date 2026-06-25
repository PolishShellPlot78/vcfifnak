"""构建 MCP Server 并注册工具。

工具设计遵循「省词元」原则：返回值默认精简，避免把长内容塞回客户端上下文。
所有工具最终调用 Router。
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from gateway.app import GatewayApp
from gateway.logging_utils import get_logger, new_trace_id
from gateway.models import ChatRequest, GatewayError

logger = get_logger("server")

_CONCISE_SYSTEM = "请直接给出精炼、准确的答案，不要寒暄、不要复述问题、不要冗余解释。"

# 单次读取代码的字符上限，避免把超大文件整体塞给模型。
_MAX_CODE_CHARS = 60_000


def _build_request(
    app: GatewayApp,
    prompt: str,
    *,
    system: str | None = None,
    max_tokens: int | None = None,
) -> ChatRequest:
    """按 response 配置构造请求（精简模式 + 词元上限）。"""
    sys_parts = []
    if app.config.response.concise:
        sys_parts.append(_CONCISE_SYSTEM)
    if system:
        sys_parts.append(system)
    sys_prompt = "\n".join(sys_parts) if sys_parts else None
    return ChatRequest.from_prompt(
        prompt,
        system=sys_prompt,
        max_tokens=max_tokens or app.config.response.max_tokens,
    )


def _read_code(path: str) -> str:
    """读取文件或目录下的文本代码，做总量截断。"""
    target = Path(path)
    if not target.exists():
        raise GatewayError(f"路径不存在：{path}")

    chunks: list[str] = []
    total = 0
    files = [target] if target.is_file() else sorted(target.rglob("*"))
    for f in files:
        if not f.is_file():
            continue
        try:
            content = f.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue  # 跳过二进制 / 不可读文件
        snippet = f"// 文件：{f}\n{content}\n"
        if total + len(snippet) > _MAX_CODE_CHARS:
            chunks.append(snippet[: _MAX_CODE_CHARS - total])
            chunks.append("\n…（内容过长已截断）")
            break
        chunks.append(snippet)
        total += len(snippet)
    return "".join(chunks)


def build_server(app: GatewayApp) -> FastMCP:
    """创建并配置 MCP Server。"""

    @asynccontextmanager
    async def lifespan(_server: FastMCP):
        await app.startup()
        try:
            yield
        finally:
            await app.shutdown()

    mcp = FastMCP("通用AI网关", lifespan=lifespan)

    @mcp.tool()
    async def ask_ai(
        prompt: str,
        provider: str | None = None,
        system: str | None = None,
        max_tokens: int | None = None,
    ) -> str:
        """向指定（或默认）AI 模型提问，返回精炼答案。

        provider 留空则走配置中的默认模型；指定模型不可用时自动切换备用模型。
        """
        new_trace_id()
        req = _build_request(app, prompt, system=system, max_tokens=max_tokens)
        resp = await app.router.ask(req, provider=provider)
        return resp.text

    @mcp.tool()
    async def ask_all(prompt: str, providers: list[str] | None = None) -> str:
        """并发询问多个模型，返回融合后的简短结论（默认不返回各模型全文）。"""
        new_trace_id()
        req = _build_request(app, prompt)
        aggregated, _ = await app.router.ask_all(req, providers=providers)
        return aggregated

    @mcp.tool()
    async def compare_answers(
        prompt: str, providers: list[str] | None = None
    ) -> str:
        """并排对比多个模型对同一问题的回答，便于发现分歧。"""
        new_trace_id()
        req = _build_request(app, prompt)
        _, responses = await app.router.ask_all(req, providers=providers)
        if not responses:
            return "（没有任何模型返回有效结果）"
        return "\n\n".join(f"【{r.provider} / {r.model}】\n{r.text}" for r in responses)

    @mcp.tool()
    async def summarize_context(
        text: str, focus: str | None = None, provider: str | None = None
    ) -> str:
        """用便宜模型把大段文本压缩成要点，主模型只需读要点，节约上下文词元。"""
        new_trace_id()
        instruction = "请把下面的内容压缩成简洁要点。"
        if focus:
            instruction += f"重点关注：{focus}。"
        req = _build_request(app, f"{instruction}\n\n内容：\n{text}")
        resp = await app.router.ask(req, provider=provider)
        return resp.text

    @mcp.tool()
    async def analyze_code(
        path: str, question: str, provider: str | None = None
    ) -> str:
        """让便宜模型读取指定文件/目录代码并只回答具体问题，主模型无需加载全部代码。"""
        new_trace_id()
        code = _read_code(path)
        prompt = (
            f"下面是项目代码，请基于代码回答问题，只输出答案。\n\n"
            f"问题：{question}\n\n代码：\n{code}"
        )
        req = _build_request(app, prompt)
        resp = await app.router.ask(req, provider=provider)
        return resp.text

    return mcp
