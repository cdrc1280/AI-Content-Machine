"""Process configuration from environment variables. Owner preferences live in modules/settings."""

import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ACM_", extra="ignore")

    data_dir: Path = REPO_ROOT / "data"
    music_dir: Path = REPO_ROOT / "music"
    agents_dir: Path = REPO_ROOT / "agents"
    static_dir: Path = REPO_ROOT / "frontend" / "dist"
    public_url: str = "http://localhost:8765"
    claude_bin: str = "claude"
    claude_timeout_seconds: int = 240

    @property
    def db_path(self) -> Path:
        return self.data_dir / "studio.db"

    @property
    def videos_dir(self) -> Path:
        return self.data_dir / "videos"

    @property
    def clip_cache_dir(self) -> Path:
        return self.data_dir / "cache" / "clips"


def read_env(name: str) -> str:
    """For the platform keys, which have no ACM_ prefix. Their names are in connections/keys.py."""
    return os.environ.get(name, "").strip()


@lru_cache
def get_config() -> Config:
    return Config()
