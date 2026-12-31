from functools import lru_cache
from typing import List, Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "AstroLogy API"
    app_env: str = "development"
    port: int = 8000
    cors_origins: List[str] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://localhost:5173"]
    )

    database_url: str = "sqlite+aiosqlite:///./astrology.db"

    jwt_secret_key: str = "dev-insecure-secret-change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 30
    refresh_cookie_name: str = "astrology_refresh_token"
    refresh_cookie_secure: Optional[bool] = None
    refresh_cookie_samesite: str = "lax"

    gemini_api_key: Optional[str] = None
    gemini_model: str = "gemini-3.5-flash-lite"

    horoscope_prewarm_enabled: bool = True
    horoscope_prewarm_hour_utc: int = 0
    horoscope_prewarm_include_tomorrow: bool = False
    horoscope_rate_limit_per_minute: int = 60

    redis_url: Optional[str] = None


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
