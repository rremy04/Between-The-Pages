"""Runtime settings, read from environment variables (and an optional .env file)."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    db_path: Path
    data_dir: Path
    frontend_dir: Path
    google_books_api_key: str | None
    anthropic_api_key: str | None
    anthropic_model: str
    cache_ttl_seconds: int


def get_settings() -> Settings:
    return Settings(
        db_path=Path(os.getenv("DB_PATH", PROJECT_ROOT / "data" / "app.db")),
        data_dir=PROJECT_ROOT / "data",
        frontend_dir=PROJECT_ROOT / "frontend",
        google_books_api_key=os.getenv("GOOGLE_BOOKS_API_KEY") or None,
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY") or None,
        anthropic_model=os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5"),
        cache_ttl_seconds=int(os.getenv("CACHE_TTL_SECONDS", "86400")),
    )
