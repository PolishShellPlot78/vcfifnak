"""配置加载与环境变量展开测试。"""

from __future__ import annotations

from pathlib import Path

import pytest

from gateway.config import load_config


def test_load_config_expands_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MY_KEY", "secret-123")
    config_file = tmp_path / "config.yaml"
    config_file.write_text(
        """
providers:
  test:
    type: openai_compatible
    base_url: http://localhost/v1
    api_key: ${MY_KEY}
    model: m
router:
  default: test
  fallback: []
""",
        encoding="utf-8",
    )

    config = load_config(config_file, tmp_path / ".env")
    assert config.providers["test"].api_key == "secret-123"
    assert config.router.default == "test"


def test_missing_env_expands_to_empty(tmp_path: Path) -> None:
    config_file = tmp_path / "config.yaml"
    config_file.write_text(
        """
providers:
  test:
    base_url: http://localhost/v1
    api_key: ${DOES_NOT_EXIST}
    model: m
router:
  default: test
""",
        encoding="utf-8",
    )
    config = load_config(config_file, tmp_path / ".env")
    # 未设置的密钥展开为空 -> Provider 视为未配置
    assert config.providers["test"].api_key == ""
    assert config.providers["test"].is_configured is False


def test_dotenv_loaded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FROM_DOTENV", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text('FROM_DOTENV="hello"\n', encoding="utf-8")
    config_file = tmp_path / "config.yaml"
    config_file.write_text(
        """
providers:
  t:
    base_url: http://x/v1
    api_key: ${FROM_DOTENV}
    model: m
router:
  default: t
""",
        encoding="utf-8",
    )
    config = load_config(config_file, env_file)
    assert config.providers["t"].api_key == "hello"
