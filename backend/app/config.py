"""Settings, read from environment variables or a .env file."""
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="MARKET_", env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://market:market@localhost:5432/market"
    jwt_secret: str = Field(min_length=32)               # no default: refuse to start without one
    token_hours: int = 12
    email_domains: list[str] = []                        # e.g. ["example.edu"]; empty allows any
    media_dir: Path = Path("media")
    max_image_mb: int = 5
    max_images: int = 5
    login_attempts: int = 8                              # per e-mail and address, per window
    login_window_seconds: int = 300


@lru_cache
def get_settings() -> Settings:
    return Settings()
