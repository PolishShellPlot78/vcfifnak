# 通用 AI 网关 MCP（Universal AI Gateway MCP）

一个面向**编程平台 AI**（Cursor / Claude Code / Cline / Roo Code 等）的统一 MCP 网关。
让你在编程平台里使用的「便宜模型」，能够把重活外包给**便宜 / 免费**的强模型，并且
**只把浓缩后的结果返回**，从而**节约词元（省钱 + 省主模型上下文）**。

> 网关本身不负责推理，只负责：调度、路由、缓存、并发、聚合。

## 它解决什么问题

在 Cursor / Claude Code 里，贵的主模型（Claude / GPT）要读大量代码、长文、做重复子任务，
非常烧词元。本网关让主模型把这些重活通过 MCP 工具外包出去：

- 把「读整个文件回答一个问题」交给便宜模型 → 主模型不必加载全部代码。
- 把「长文压缩成要点」交给便宜模型 → 主模型只读要点。
- 重复问题命中缓存 → 底层不再付费。
- 多模型并发 + 融合 → 默认只回一段简短结论，而不是多份全文。

**核心铁律**：网关返回值会被塞回编程平台 AI 的上下文、按词元计费，所以所有工具默认返回精简结果。

## 架构

```
用户
  ↓
Claude Code / Cursor / Cline / Roo Code（MCP 客户端）
  ↓
通用 AI 网关 MCP（MCP Server）
  ↓
Router（路由 / 容错 / 缓存 / 并发 / 聚合）
  ↓
Provider（统一接口）
  ↓
DeepSeek / Gemini / Groq / Qwen / OpenRouter / 本地模型 …
```

设计原则：**Provider 与 MCP 解耦**。MCP 不直接操作模型，一切模型都是 Provider。
新增模型 = 新增一个 Provider（多数情况下只需在 `config.yaml` 加一段配置，无需改代码）。

## 目录结构

```
gateway/
├── server/      MCP Server，暴露工具，最终调用 Router
├── router/      系统大脑：路由、并发引擎、结果聚合
├── providers/   Provider 统一接口 + 通用 OpenAI 兼容实现 + 注册表
├── browser/     浏览器自动化 Provider（V2 计划，占位）
├── cache/       SQLite 缓存（缓存键含 provider+model+参数+prompt）
├── config/      配置加载（YAML + .env + ${ENV} 展开 + pydantic 校验）
├── models/      统一请求/响应数据模型与异常类型
├── app.py       应用装配与生命周期
└── logging_utils.py  日志（含贯穿一次请求的 trace_id）
config.yaml      主配置
.env.example     密钥示例（复制为 .env 使用）
main.py          启动入口（stdio 传输）
tests/           mock 测试（不发起真实网络请求）
```

## 快速开始

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置密钥：复制 .env.example 为 .env，填入你拥有的 API key
cp .env.example .env

# 3. 启动（stdio）
python main.py
```

### 在 MCP 客户端中接入

以 Claude Code / Cursor 的 MCP 配置为例：

```json
{
  "mcpServers": {
    "ai-gateway": {
      "command": "python",
      "args": ["main.py"],
      "cwd": "<本项目所在目录>"
    }
  }
}
```

## 配置说明（config.yaml）

- **providers**：定义可用模型。`type: openai_compatible` 的 Provider 共用同一实现，
  只靠 `base_url` / `api_key` / `model` 区分，可任意自定义新增（含自建服务、本地 Ollama）。
- **router**：`default` 默认模型；`fallback` 备用链（主选失败时依次切换）。
- **response**：返回值长度控制（`concise` 精简模式 + `max_tokens`），省词元核心。
- **cache**：SQLite 缓存与 TTL；缓存键已包含模型与参数，避免串味。
- **concurrency**：并发模式 `sequential | parallel | race`。
- **aggregator**：多模型结果融合方式 `concat`（拼接）或 `summarize`（用便宜模型总结成短结论）。

密钥用 `${ENV_VAR}` 引用，从 `.env` / 环境变量读取，**绝不写死在配置或代码里**。

### 自定义 / 新增任意模型

```yaml
providers:
  my_model:
    type: openai_compatible
    base_url: https://你的服务地址/v1
    api_key: ${MY_KEY}
    model: 任意模型名
    tags: [custom]
```

## MCP 工具

| 工具 | 作用 | 关键参数 |
| --- | --- | --- |
| `ask_ai` | 向指定/默认模型提问，返回精炼答案 | `prompt`, `provider?` |
| `ask_all` | 并发问多个模型，返回**融合后的简短结论** | `prompt`, `providers?` |
| `compare_answers` | 并排对比多个模型的回答 | `prompt`, `providers?` |
| `summarize_context` | 用便宜模型把长文压成要点 | `text`, `focus?` |
| `analyze_code` | 让便宜模型读代码并只回答具体问题 | `path`, `question` |

所有工具失败时会按 `router.fallback` 自动切换备用模型。

## 关于免费网页版模型（浏览器自动化）

`browser/` 下的 `BrowserProvider` 是 **V2 计划功能**，用于驱动 ChatGPT / Gemini / Kimi 等
免费网页版。它能「白嫖」网页版能力，但有明确风险：**违反服务条款、易封号、DOM 易变、难以并发**。
因此当前版本**不进入核心路径、默认不实现**。推荐主力使用「免费 / 近乎免费的 API」路线
（Gemini 免费额度、Groq 免费、Qwen 免费额度、DeepSeek 极低价、本地 Ollama），稳定且不违规。

## 开发与测试

```bash
pip install -r requirements-dev.txt
pytest -q
```

测试全部使用 Mock Provider / `httpx.MockTransport`，**不发起真实网络请求**，无需任何 API key。

## 路线图

- **V1（当前）**：通用 OpenAI 兼容 Provider、显式路由 + 容错、SQLite 缓存、并发、结果聚合、
  上下文压缩工具、MCP Server。
- **V2**：浏览器自动化 Provider（会话/Cookie 持久化）、规则路由、Redis 缓存、Web Dashboard。
- **V3**：AI 智能路由决策、自动模型评分、成本/质量自动优化。

## 设计取舍（重要）

1. **API 优先，浏览器自动化降级为可选插件**：网页自动化脆弱且违规，不作主路径。
2. **路由分档演进**：V1 显式路由，避免一上来就做「智能大脑」式的关键词硬路由。
3. **统一抽象优先**：`BaseProvider` + 统一请求/响应模型是长期可扩展的关键，且预留了流式接口。
4. **返回值必须短**：这是「给编程 AI 省词元」目标下最重要的设计约束。
