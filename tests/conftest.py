"""Shared pytest fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

from hatenabookmark.config import Config


@pytest.fixture
def tmp_config_path(tmp_path: Path) -> Path:
    """A temporary config file path; file does not yet exist."""
    return tmp_path / "config.toml"


@pytest.fixture
def tmp_config_dir(tmp_path: Path) -> Path:
    """A temporary config directory; nothing inside yet."""
    d = tmp_path / "hatenabookmark"
    d.mkdir()
    return d


@pytest.fixture
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure HATENA_* env vars don't leak into a test."""
    for name in (
        "HATENA_CONSUMER_KEY",
        "HATENA_CONSUMER_SECRET",
        "HATENA_ACCESS_TOKEN",
        "HATENA_ACCESS_TOKEN_SECRET",
        "HATENA_USER_AGENT",
    ):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def authed_config(tmp_config_path: Path) -> Config:
    """A Config object with all four credentials pre-set, not yet saved."""
    return Config(
        config_path=tmp_config_path,
        consumer_key="ck_test_12345678",
        consumer_secret="cs_test_abcdefgh",
        access_token="at_test_xyz",
        access_token_secret="ats_test_zyxw",
    )
