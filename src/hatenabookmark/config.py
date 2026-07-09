"""Configuration management for hatenabookmark.

Configuration is stored in TOML at a platform-specific path (XDG-compliant
on Linux), with file permissions set to 0600 (owner read/write only).

Environment variables override config file values:
  HATENA_CONSUMER_KEY, HATENA_CONSUMER_SECRET
  HATENA_ACCESS_TOKEN, HATENA_ACCESS_TOKEN_SECRET
  HATENA_USER_AGENT
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import tomlkit
from platformdirs import user_config_dir

APP_NAME = "hatenabookmark"
APP_AUTHOR = "toripi"  # XDG spec uses author for path uniqueness

DEFAULT_USER_AGENT = "hatenabookmark/0.1.0 (+https://github.com/toripi/hatenabookmark)"

_ENV_VAR_NAMES = {
    "consumer_key": "HATENA_CONSUMER_KEY",
    "consumer_secret": "HATENA_CONSUMER_SECRET",
    "access_token": "HATENA_ACCESS_TOKEN",
    "access_token_secret": "HATENA_ACCESS_TOKEN_SECRET",
    "user_agent": "HATENA_USER_AGENT",
}


@dataclass
class Config:
    """In-memory representation of the user's configuration.

    Attributes are loaded with the following precedence (highest first):
    1. Environment variables (HATENA_CONSUMER_KEY, etc.)
    2. TOML config file
    3. Default values
    """

    config_path: Path
    consumer_key: str = ""
    consumer_secret: str = ""
    access_token: str = ""
    access_token_secret: str = ""
    user_agent: str = DEFAULT_USER_AGENT
    default_tags: list[str] = field(default_factory=list)
    default_private: bool = False

    # ---------- path helpers ----------
    @classmethod
    def config_dir(cls) -> Path:
        """Return the platform-specific configuration directory."""
        return Path(user_config_dir(APP_NAME, APP_AUTHOR, roaming=False))

    @classmethod
    def config_path(cls) -> Path:
        """Return the full path to the configuration file."""
        return cls.config_dir() / "config.toml"

    # ---------- load / save ----------
    @classmethod
    def load(cls, path: Path | None = None) -> Config:
        """Load configuration from disk, layering env vars on top.

        If the config file does not exist, an empty config is returned;
        env vars and defaults still apply.
        """
        cfg_path = path or cls.config_path()
        file_data: dict = {}
        if cfg_path.exists():
            with cfg_path.open("r", encoding="utf-8") as f:
                doc = tomlkit.load(f)
            # tomlkit documents support dict() conversion
            file_data = dict(doc)
        cfg = cls(
            config_path=cfg_path,
            consumer_key=file_data.get("consumer_key", ""),
            consumer_secret=file_data.get("consumer_secret", ""),
            access_token=file_data.get("access_token", ""),
            access_token_secret=file_data.get("access_token_secret", ""),
            user_agent=file_data.get("user_agent", DEFAULT_USER_AGENT),
            default_tags=list(file_data.get("default_tags", [])),
            default_private=bool(file_data.get("default_private", False)),
        )
        cfg._apply_env_overrides()
        return cfg

    def save(self) -> None:
        """Persist configuration to disk.

        Creates parent directories as needed. Sets file mode to 0600
        to protect secrets at rest. Does NOT write env-only overrides
        (those live in the environment, not the file).
        """
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        doc = tomlkit.document()
        doc.add("consumer_key", self.consumer_key)
        doc.add("consumer_secret", self.consumer_secret)
        doc.add("access_token", self.access_token)
        doc.add("access_token_secret", self.access_token_secret)
        doc.add("user_agent", self.user_agent)
        doc.add("default_tags", tomlkit.array(self.default_tags).multiline(True))
        doc.add("default_private", self.default_private)
        with self.config_path.open("w", encoding="utf-8") as f:
            tomlkit.dump(doc, f)
        # Restrict to owner read/write. Use os.chmod for portability.
        os.chmod(self.config_path, 0o600)

    def _apply_env_overrides(self) -> None:
        """Overlay HATENA_* environment variables onto loaded values."""
        for attr, env_name in _ENV_VAR_NAMES.items():
            value = os.environ.get(env_name)
            if value:
                setattr(self, attr, value)

    # ---------- status helpers ----------
    @property
    def has_consumer(self) -> bool:
        return bool(self.consumer_key and self.consumer_secret)

    @property
    def has_access_token(self) -> bool:
        return bool(self.access_token and self.access_token_secret)

    @property
    def is_fully_authenticated(self) -> bool:
        return self.has_consumer and self.has_access_token

    def masked_dict(self) -> dict:
        """Return config as a dict with secrets masked for display."""
        return {
            "config_path": str(self.config_path),
            "consumer_key": _mask(self.consumer_key),
            "consumer_secret": _mask(self.consumer_secret),
            "access_token": _mask(self.access_token),
            "access_token_secret": _mask(self.access_token_secret),
            "user_agent": self.user_agent,
            "default_tags": list(self.default_tags),
            "default_private": self.default_private,
        }


def _mask(value: str, *, visible: int = 4) -> str:
    """Mask a secret, keeping the first `visible` characters visible."""
    if not value:
        return ""
    if len(value) <= visible:
        return "*" * len(value)
    return f"{value[:visible]}{'*' * (len(value) - visible)}"
