"""Tests for hatenabookmark.config."""

from __future__ import annotations

import os
import stat

from hatenabookmark.config import Config, _mask


class TestMask:
    def test_empty(self) -> None:
        assert _mask("") == ""

    def test_short(self) -> None:
        assert _mask("ab") == "**"

    def test_long(self) -> None:
        # visible=4 default
        assert _mask("abcdefghij") == "abcd******"


class TestLoadSave:
    def test_load_missing_returns_defaults(self, tmp_config_path, clean_env) -> None:
        cfg = Config.load(path=tmp_config_path)
        assert cfg.consumer_key == ""
        assert cfg.user_agent.startswith("hatenabookmark/")
        assert cfg.default_tags == []
        assert cfg.default_private is False

    def test_save_creates_file_with_0600(self, tmp_config_path, clean_env) -> None:
        cfg = Config(
            config_path=tmp_config_path,
            consumer_key="ck",
            consumer_secret="cs",
            access_token="at",
            access_token_secret="ats",
        )
        cfg.save()
        assert tmp_config_path.exists()
        mode = stat.S_IMODE(os.stat(tmp_config_path).st_mode)
        assert mode == 0o600

    def test_save_creates_parent_dirs(self, tmp_path, clean_env) -> None:
        nested = tmp_path / "a" / "b" / "config.toml"
        cfg = Config(config_path=nested, consumer_key="ck")
        cfg.save()
        assert nested.exists()

    def test_roundtrip(self, tmp_config_path, clean_env) -> None:
        original = Config(
            config_path=tmp_config_path,
            consumer_key="ck_12345678",
            consumer_secret="cs_87654321",
            access_token="at_1111",
            access_token_secret="ats_2222",
            default_tags=["python", "cli"],
            default_private=True,
        )
        original.save()
        loaded = Config.load(path=tmp_config_path)
        assert loaded.consumer_key == "ck_12345678"
        assert loaded.consumer_secret == "cs_87654321"
        assert loaded.access_token == "at_1111"
        assert loaded.access_token_secret == "ats_2222"
        assert loaded.default_tags == ["python", "cli"]
        assert loaded.default_private is True

    def test_env_overrides_file(self, tmp_config_path, monkeypatch) -> None:
        cfg = Config(
            config_path=tmp_config_path,
            consumer_key="from_file_12345",
        )
        cfg.save()
        monkeypatch.setenv("HATENA_CONSUMER_KEY", "from_env_999999")
        loaded = Config.load(path=tmp_config_path)
        assert loaded.consumer_key == "from_env_999999"


class TestStatus:
    def test_status_flags(self, tmp_config_path, clean_env) -> None:
        cfg = Config.load(path=tmp_config_path)
        assert cfg.has_consumer is False
        assert cfg.has_access_token is False
        assert cfg.is_fully_authenticated is False

        cfg.consumer_key = "ck"
        cfg.consumer_secret = "cs"
        assert cfg.has_consumer is True
        assert cfg.is_fully_authenticated is False

        cfg.access_token = "at"
        cfg.access_token_secret = "ats"
        assert cfg.is_fully_authenticated is True


class TestMaskedDict:
    def test_masks_secrets(self, tmp_config_path, clean_env) -> None:
        cfg = Config(
            config_path=tmp_config_path,
            consumer_key="abcdefghij",
            consumer_secret="ABCDEFGHIJ",
            access_token="1234567890",
            access_token_secret="0987654321",
        )
        masked = cfg.masked_dict()
        assert masked["consumer_key"].startswith("abcd")
        assert "abcdefghij" not in masked["consumer_key"]
        assert "ABCDEFGHIJ" not in masked["consumer_secret"]
        assert masked["user_agent"] == cfg.user_agent
        assert masked["config_path"] == str(tmp_config_path)
