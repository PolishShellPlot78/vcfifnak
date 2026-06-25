"""配置加载器：读取 YAML、加载 .env、展开 ${ENV_VAR} 占位符。"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml

from gateway.config.schema import GatewayConfig

_ENV_PATTERN = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


def _load_dotenv(path: Path) -> None:
    """极简 .env 加载器，避免引入额外依赖。仅处理 KEY=VALUE 行。

    已存在于环境中的变量不会被覆盖。
    """
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _expand_env(value: Any) -> Any:
    """递归展开字符串中的 ${VAR} 占位符；未设置的变量展开为空字符串。"""
    if isinstance(value, str):
        return _ENV_PATTERN.sub(lambda m: os.environ.get(m.group(1), ""), value)
    if isinstance(value, dict):
        return {k: _expand_env(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_expand_env(v) for v in value]
    return value


def load_config(
    config_path: str | Path = "config.yaml",
    env_path: str | Path = ".env",
) -> GatewayConfig:
    """加载并校验网关配置。

    顺序：先加载 .env 到环境变量 -> 读取 YAML -> 展开 ${VAR} -> pydantic 校验。
    """
    _load_dotenv(Path(env_path))

    config_file = Path(config_path)
    if not config_file.exists():
        raise FileNotFoundError(f"找不到配置文件：{config_file}")

    raw = yaml.safe_load(config_file.read_text(encoding="utf-8")) or {}
    expanded = _expand_env(raw)
    return GatewayConfig.model_validate(expanded)
