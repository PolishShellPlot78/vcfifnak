"""日志系统：统一格式，并通过 contextvar 贯穿一次请求的 trace_id。

排查多模型并发问题时，trace_id 能把 Router -> Provider -> Cache 的日志串起来。
"""

from __future__ import annotations

import contextvars
import logging
import uuid
from pathlib import Path

# 当前请求的 trace_id；并发场景下各协程互不干扰。
_trace_id: contextvars.ContextVar[str] = contextvars.ContextVar("trace_id", default="-")


def new_trace_id() -> str:
    """生成并设置一个新的 trace_id，返回其值。"""
    tid = uuid.uuid4().hex[:8]
    _trace_id.set(tid)
    return tid


def get_trace_id() -> str:
    return _trace_id.get()


class _TraceFilter(logging.Filter):
    """把当前 trace_id 注入到每条日志记录。"""

    def filter(self, record: logging.LogRecord) -> bool:
        record.trace_id = get_trace_id()
        return True


def setup_logging(level: str = "INFO", log_dir: str | Path = "logs") -> None:
    """初始化根日志器：同时输出到控制台与文件。"""
    log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)

    fmt = "%(asctime)s | %(levelname)s | trace=%(trace_id)s | %(name)s | %(message)s"
    formatter = logging.Formatter(fmt)

    root = logging.getLogger("gateway")
    root.setLevel(level)
    root.handlers.clear()

    console = logging.StreamHandler()
    console.setFormatter(formatter)
    console.addFilter(_TraceFilter())
    root.addHandler(console)

    file_handler = logging.FileHandler(log_path / "gateway.log", encoding="utf-8")
    file_handler.setFormatter(formatter)
    file_handler.addFilter(_TraceFilter())
    root.addHandler(file_handler)

    root.propagate = False


def get_logger(name: str) -> logging.Logger:
    """获取 gateway 命名空间下的子日志器。"""
    return logging.getLogger(f"gateway.{name}")
