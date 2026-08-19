"""Application settings loaded from environment variables (via .env)."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

_TRUE_VALUES = {"1", "true", "yes", "on"}


def _get_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in _TRUE_VALUES


def _get_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw)
    except ValueError:
        return default


@dataclass(frozen=True, slots=True)
class Settings:
    bot_token: str
    digest_cron: str
    max_items: int
    llm_summary: bool
    openai_api_key: str | None
    openai_base_url: str | None
    openai_model: str
    db_path: str

    @property
    def llm_enabled(self) -> bool:
        """LLM summaries require both the feature flag and a key present."""
        return self.llm_summary and bool(self.openai_api_key)


def load_settings() -> Settings:
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError(
            "BOT_TOKEN is not set. Copy .env.example to .env and fill it in."
        )
    return Settings(
        bot_token=token,
        digest_cron=os.getenv("DIGEST_CRON", "0 9 * * *").strip(),
        max_items=_get_int("MAX_ITEMS", 5),
        llm_summary=_get_bool("LLM_SUMMARY", False),
        openai_api_key=(os.getenv("OPENAI_API_KEY") or "").strip() or None,
        openai_base_url=(os.getenv("OPENAI_BASE_URL") or "").strip() or None,
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip(),
        db_path=os.getenv("DB_PATH", "news_digest.db").strip(),
    )
