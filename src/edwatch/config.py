"""Settings, read once from the environment (and .env if present)."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _env_int(name: str, default: int) -> int:
    try:
        return int(_env(name, str(default)))
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    try:
        return float(_env(name, str(default)))
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    # LLM
    llm_provider: str = field(default_factory=lambda: _env("LLM_PROVIDER", "anthropic"))
    llm_model: str = field(default_factory=lambda: _env("LLM_MODEL", ""))
    llm_base_url: str = field(default_factory=lambda: _env("LLM_BASE_URL", ""))
    llm_api_key: str = field(default_factory=lambda: _env("LLM_API_KEY", ""))
    # USD per million tokens, for the cost note. Defaults match the default model.
    price_in_per_mtok: float = field(default_factory=lambda: _env_float("LLM_PRICE_IN_PER_MTOK", -1))
    price_out_per_mtok: float = field(default_factory=lambda: _env_float("LLM_PRICE_OUT_PER_MTOK", -1))

    # Pipeline knobs
    lookback_days: int = field(default_factory=lambda: _env_int("LOOKBACK_DAYS", 7))
    max_items_to_score: int = field(default_factory=lambda: _env_int("MAX_ITEMS_TO_SCORE", 40))
    min_score_in_digest: int = field(default_factory=lambda: _env_int("MIN_SCORE_IN_DIGEST", 5))
    max_items_in_digest: int = field(default_factory=lambda: _env_int("MAX_ITEMS_IN_DIGEST", 15))
    llm_concurrency: int = field(default_factory=lambda: _env_int("LLM_CONCURRENCY", 4))
    analyst_enabled: bool = field(default_factory=lambda: _env("ANALYST_ENABLED", "true").lower() == "true")

    # Storage & delivery
    data_dir: Path = field(default_factory=lambda: ROOT / _env("DATA_DIR", "data"))
    digest_dir: Path = field(default_factory=lambda: ROOT / _env("DIGEST_DIR", "digests"))
    slack_webhook_url: str = field(default_factory=lambda: _env("SLACK_WEBHOOK_URL"))
    discord_webhook_url: str = field(default_factory=lambda: _env("DISCORD_WEBHOOK_URL"))

    # Sources
    github_token: str = field(default_factory=lambda: _env("GITHUB_TOKEN"))
    sources_file: Path = field(default_factory=lambda: ROOT / "config" / "sources.toml")
    product_context_file: Path = field(default_factory=lambda: ROOT / "config" / "product_context.md")

    # Scheduler
    schedule_every_hours: float = field(default_factory=lambda: _env_float("SCHEDULE_EVERY_HOURS", 24))

    @property
    def db_path(self) -> Path:
        return self.data_dir / "edwatch.db"

    @property
    def model(self) -> str:
        if self.llm_model:
            return self.llm_model
        if self.llm_provider == "codex":
            return "codex (default model)"
        return "claude-opus-5-5" if self.llm_provider == "anthropic" else "llama-3.3-70b-versatile"

    def prices(self) -> tuple[float, float]:
        """(input, output) USD per million tokens, for the cost estimate."""
        if self.price_in_per_mtok >= 0 and self.price_out_per_mtok >= 0:
            return self.price_in_per_mtok, self.price_out_per_mtok
        return KNOWN_PRICES.get(self.model, (0.0, 0.0))

    def sources(self) -> dict:
        with open(self.sources_file, "rb") as f:
            return tomllib.load(f)

    def product_context(self) -> str:
        return self.product_context_file.read_text(encoding="utf-8")


# USD per million tokens (input, output). Free tiers report 0.
KNOWN_PRICES: dict[str, tuple[float, float]] = {
    "claude-opus-5-5": (4.0, 20.0),
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-haiku-5-5": (0.10, 0.50),
}


def get_settings() -> Settings:
    return Settings()
