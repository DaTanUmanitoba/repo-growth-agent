"""Environment/config loading. Reads .env if present, falls back to real env vars."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

MODEL = os.environ.get("RGA_MODEL", "claude-sonnet-5")


@dataclass(frozen=True)
class Settings:
    anthropic_api_key: str
    github_token: str | None
    model: str = MODEL


def load_settings() -> Settings:
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise RuntimeError(
            "ANTHROPIC_API_KEY 未设置。复制 .env.example 为 .env 并填入你的 key，"
            "或者 export ANTHROPIC_API_KEY=... 后再运行。"
        )
    return Settings(
        anthropic_api_key=key,
        github_token=os.environ.get("GITHUB_TOKEN"),
    )
